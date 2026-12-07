"""Pure checks for the GNSS successor's separate archive and executing pins."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments import mechanical_r2_gnss_finish_probe as subject
from experiments import mechanical_r2_interface_probe as historical
from experiments import mechanical_r2_material_plan as materials


REPLACEMENTS = {
    "experiments/mechanical_r2_material_plan.py": (
        "7d21b289c5eeaa061d98b56016b296423ecb14b91f531a39df1c5c473a6f32d0",
        "f1ddf6091c9c19138405b55a44715271b1c17a869cba1839d506d2cad01b3e3f",
    ),
    "experiments/mechanical_r2_docking.py": (
        "983c9a32e2932878c2d09d8144019ea539aed08dc99e86ab94e8d5da8d062352",
        "21f34b772f6856ce6ff0702e3ef495ef18b2655667562578e2146d9f614a0987",
    ),
}
PRODUCER_FILES = (
    "experiments/mechanical_r2_boolean.py",
    "experiments/mechanical_r2_cad.py",
    "experiments/mechanical_r2_checkpoints.py",
    "experiments/mechanical_r2_docking.py",
    "experiments/mechanical_r2_exterior.py",
    "experiments/mechanical_r2_features.py",
    "experiments/mechanical_r2_geometry.py",
    "experiments/mechanical_r2_inventory.py",
    "experiments/mechanical_r2_ligaments.py",
    "experiments/mechanical_r2_loads.py",
    "experiments/mechanical_r2_material_plan.py",
    "experiments/mechanical_r2_population.py",
    "experiments/mechanical_r2_routing.py",
    "experiments/mechanical_r2_routing_support.py",
    "experiments/mechanical_r2_study.py",
    "experiments/mechanical_r2_subassembly_run.py",
    "experiments/mechanical_r2_system_cad.py",
    "experiments/mechanical_r2_system_run.py",
    "experiments/mechanics.py",
    "experiments/packaging_cad.py",
    "experiments/solar_packaging.py",
    "experiments/solar_revision.py",
    historical.PANEL_SOURCE,
)
SUPPLEMENTAL_FILES = (
    "experiments/mechanical_r2_interface_probe.py",
    "experiments/mechanical_r2_probe_controls.py",
    "experiments/mechanical_r2_gnss_finish_probe.py",
    "configs/mechanical-r2/cad-requirements-lock.txt",
    "research/sources/mechanical-r2-materials-2026-12-05/materials.json",
)


def synthetic_digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class GNSSSourceProofTests(unittest.TestCase):
    def setUp(self):
        old = {path: synthetic_digest(path) for path in PRODUCER_FILES}
        old.update({path: pair[0] for path, pair in REPLACEMENTS.items()})
        self.frozen = {f"{historical.PRODUCER}:{path}": digest for path, digest in old.items()}
        self.frozen[f"{historical.PRODUCER}:{historical.FREEZE}"] = historical.FREEZE_HASH
        self.frozen.update({f"{historical.PACKET}:{historical.RUN}/{name}": digest
                            for name, digest in historical.PACKET_HASHES.items()})
        self.supplement = {path: synthetic_digest(path) for path in SUPPLEMENTAL_FILES}
        self.current = {**old, **self.supplement}
        self.current.update({path: pair[1] for path, pair in REPLACEMENTS.items()})
        self.assertEqual(len(self.frozen), 30)
        self.assertEqual(len(self.current), 28)

    def verify(self, archive, current, supplement=None):
        subject.verify_source_maps(archive, current, expected_frozen=self.frozen,
                                   supplemental_current=(self.supplement if supplement is None
                                                         else supplement))

    def test_archive_and_executing_successor_maps_are_independent(self):
        archive, current = self.frozen.copy(), self.current.copy()
        self.verify(archive, current)
        self.assertEqual(archive, self.frozen)
        self.assertEqual(current, self.current)
        for path, (old, new) in REPLACEMENTS.items():
            self.assertEqual(archive[f"{historical.PRODUCER}:{path}"], old)
            self.assertEqual(current[path], new)

    def test_rejects_archived_sibling_replacement_and_wrong_packet_identity(self):
        for path, (_, new) in REPLACEMENTS.items():
            with self.subTest(path=path):
                changed = {**self.frozen, f"{historical.PRODUCER}:{path}": new}
                with self.assertRaises(ValueError):
                    self.verify(changed, self.current)
        key = f"{historical.PACKET}:{historical.RUN}/runtime.json"
        changed = self.frozen.copy()
        changed[f"{historical.PRODUCER}:{historical.RUN}/runtime.json"] = changed.pop(key)
        with self.assertRaises(ValueError):
            self.verify(changed, self.current)

    def test_rejects_old_or_unreviewed_local_hashes_and_inherited_changes(self):
        for path, (old, _) in REPLACEMENTS.items():
            for digest in (old, synthetic_digest("unreviewed replacement")):
                with self.subTest(path=path, digest=digest):
                    with self.assertRaises(ValueError):
                        self.verify(self.frozen, {**self.current, path: digest})
        inherited = "experiments/mechanical_r2_cad.py"
        with self.assertRaises(ValueError):
            self.verify(self.frozen, {**self.current, inherited: synthetic_digest("changed CAD")})

    def test_rejects_missing_or_extra_paths_even_with_same_cardinality(self):
        inherited = "experiments/mechanical_r2_cad.py"
        missing = self.current.copy()
        digest = missing.pop(inherited)
        for current in (missing, {**missing, "experiments/undeclared.py": digest}):
            with self.subTest(count=len(current)):
                with self.assertRaises(ValueError):
                    self.verify(self.frozen, current)
        archive = self.frozen.copy()
        archive.pop(f"{historical.PACKET}:{historical.RUN}/units/roof.step.gz")
        with self.assertRaises(ValueError):
            self.verify(archive, self.current)

    def test_supplement_cannot_override_inherited_or_add_arbitrary_paths(self):
        inherited = "experiments/mechanical_r2_cad.py"
        for path in (inherited, "experiments/unregistered_extension.py"):
            with self.subTest(path=path):
                extra = synthetic_digest(path + " override")
                with self.assertRaises(ValueError):
                    self.verify(self.frozen, {**self.current, path: extra},
                                {**self.supplement, path: extra})

    def test_expected_pinset_cannot_substitute_an_inherited_source_path(self):
        old_path = "experiments/mechanics.py"
        new_path = "experiments/undeclared_substitute.py"
        archive = self.frozen.copy()
        archive[f"{historical.PRODUCER}:{new_path}"] = archive.pop(
            f"{historical.PRODUCER}:{old_path}")
        current = self.current.copy()
        current[new_path] = current.pop(old_path)
        with self.assertRaises(ValueError):
            subject.verify_source_maps(archive, current, expected_frozen=archive,
                                       supplemental_current=self.supplement)


STRIP = "wing/GNSS-socket-strip"
FINISH_MM = [29, 7.75, 1.6]
NATIVE_BYTES = b"opaque mock BREP"


def native_sample(extent=None):
    dimensions = FINISH_MM.copy() if extent is None else list(extent)
    origin = [230.0, 170.0, 125.0]
    return {
        "valid": True,
        "solid_count": 1,
        "extent_mm": dimensions,
        "properties": {
            "valid": True,
            "volume_mm3": 337.0,
            "com_mm": [244.5, 173.8, 125.8],
            "central_inertia_mm5": [[1800.0, 0.0, 0.0], [0.0, 23700.0, 0.0],
                                    [0.0, 0.0, 25400.0]],
            "bounds_mm": [origin, [datum + span for datum, span in zip(origin, dimensions)]],
        },
    }


class GNSSCollectorTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "067"
        self.strip = {"id": STRIP, "kind": "box", "xyz": [0, 0, 0], "size": [29, 9, 1.6],
                      "cuts": [{"kind": "box", "xyz": [-1, -.1, -.1], "size": [31, 1.35, 1.8]}]}
        self.design = {"instances": {STRIP: self.strip, "unused": {"id": "not constructed"}}}
        root = Path(__file__).resolve().parents[1]
        self.released = json.loads((root / SUPPLEMENTAL_FILES[-1]).read_text())
        self.steps = []
        self.input_gate = self.enterContext(patch.object(subject, "verify_inputs",
                                                         side_effect=self.verify_inputs))
        self.runtime_gate = self.enterContext(patch.object(subject, "verify_runtime",
                                                           side_effect=self.verify_runtime))
        self.measure = self.enterContext(patch.object(subject, "native_measure",
                                                       side_effect=self.measure_strip))
        self.full_audit = self.enterContext(patch.object(
            materials, "audit", side_effect=AssertionError("Unexpected full material audit")))
        self.native = native_sample()

    def verify_inputs(self, manifest):
        self.assertTrue(self.out.is_dir())
        self.assertEqual(list(self.out.iterdir()), [])
        self.steps.append("input")
        manifest["frozen_input_hashes"] = {"archived": "a" * 64}
        manifest["executing_source_hashes"] = {"current": "b" * 64}
        return self.design, self.released

    def verify_runtime(self, manifest):
        self.assertEqual(self.steps, ["input"])
        self.steps.append("runtime")
        manifest["executing"] = {"python": "3.11.15"}

    def measure_strip(self, descriptor):
        self.assertEqual(self.steps, ["input", "runtime"])
        self.assertEqual(descriptor, self.strip)
        self.steps.append("native")
        return self.native, NATIVE_BYTES

    def manifest(self):
        data = json.loads((self.out / "manifest.json").read_bytes())
        self.assertIs(data["eligible_final_verdict"], False)
        self.assertIs(data["fabrication_ready"], False)
        return data

    def measurement(self):
        return json.loads((self.out / "gnss-finish.json").read_bytes())

    def test_only_frozen_strip_is_measured_against_independent_material_target(self):
        design, released = deepcopy(self.design), deepcopy(self.released)

        self.assertEqual(subject.run(self.out), 0)

        self.assertEqual(self.steps, ["input", "runtime", "native"])
        self.measure.assert_called_once_with(self.strip)
        self.full_audit.assert_not_called()
        self.assertEqual(self.design, design)
        self.assertEqual(self.released, released)
        manifest = self.manifest()
        self.assertEqual(manifest["status"], "diagnostic-completed")
        measurement = self.measurement()
        self.assertEqual(measurement["part"], STRIP)
        self.assertEqual(measurement["expected_extent_mm"], FINISH_MM)
        self.assertEqual(measurement["measured"]["extent_mm"], FINISH_MM)
        self.assertEqual(measurement["measured"]["properties"], self.native["properties"])
        self.assertEqual(measurement["stock_blank_mm"], [29, 9, 1.6])
        self.assertEqual(measurement["extent_tolerance_mm"], .002)
        self.assertIs(measurement["native_bore_measurement"], False)
        for name in ("gnss-finish.json", "gnss-finish.brep"):
            body = (self.out / name).read_bytes()
            self.assertEqual(manifest["outputs"][name], hashlib.sha256(body).hexdigest())
        self.assertEqual((self.out / "gnss-finish.brep").read_bytes(), NATIVE_BYTES)

    def test_rejects_invalid_disconnected_nonfinite_or_wrong_extent_and_retains_measurement(self):
        cases = []
        for changed in (
            {"valid": False},
            {"solid_count": 2},
            {"solid_count": True},
            {"extent_mm": [29, float("nan"), 1.6]},
            {"extent_mm": [29, "7.75", 1.6]},
            {"extent_mm": [29, 7.749, 1.6]},
        ):
            cases.append({**native_sample(), **changed})
        # Keep each rejected physical extent internally coherent with its bounds.
        # The final case differs by only 0.0015 mm on each of two axes.
        for dims in ([29, 9, 1.6], [29, 7.5, 1.6], [29, 7.753, 1.6], [29.0015, 7.7515, 1.6]):
            cases.append(native_sample(dims))
        for changed in (
            {"valid": False},
            {"volume_mm3": -1},
            {"volume_mm3": 0},
            {"volume_mm3": float("inf")},
            {"volume_mm3": True},
            {"com_mm": [244.5, float("nan"), 125.8]},
            {"com_mm": [244.5, "173.8", 125.8]},
            {"central_inertia_mm5": [[1800, 0, 0], [0, 23700, 0], [0, 0, float("inf")]]},
            {"central_inertia_mm5": [[1800, 0, 0], [0, 23700, 0]]},
            {"bounds_mm": [[230, 170, 125], [229, 177.75, 126.6]]},
            {"bounds_mm": [[230, 170, 125], [259, float("inf"), 126.6]]},
        ):
            sample = native_sample()
            sample["properties"].update(changed)
            cases.append(sample)
        for measurement in cases:
            with self.subTest(measurement=measurement), TemporaryDirectory() as directory:
                self.out = Path(directory) / "067"
                self.steps.clear()
                self.native = measurement
                self.assertEqual(subject.run(self.out), 1)
                self.assertEqual(self.steps, ["input", "runtime", "native"])
                self.assertEqual(self.manifest()["status"], "failed")
                report = self.measurement()
                self.assertEqual(report["expected_extent_mm"], FINISH_MM)
                self.assertIs(report["extent_pass"], False)
                self.assertEqual((self.out / "gnss-finish.brep").read_bytes(), NATIVE_BYTES)

    def test_failed_hash_gate_preserves_partial_receipts_and_never_reaches_runtime(self):
        def bad_digest(manifest):
            manifest["frozen_input_hashes"] = {"already verified": "a" * 64}
            raise ValueError("successor source digest mismatch")
        self.input_gate.side_effect = bad_digest
        self.assertEqual(subject.run(self.out), 1)
        self.runtime_gate.assert_not_called()
        self.measure.assert_not_called()
        manifest = self.manifest()
        self.assertEqual(manifest["frozen_input_hashes"], {"already verified": "a" * 64})
        self.assertIn("successor source digest mismatch", json.dumps(manifest["error"]))

    def test_failed_runtime_gate_preserves_observed_identity_and_never_measures(self):
        def bad_version(manifest):
            manifest["executing"] = {"python": "wrong fixture version"}
            raise ValueError("runtime pin mismatch")
        self.runtime_gate.side_effect = bad_version
        self.assertEqual(subject.run(self.out), 1)
        self.input_gate.assert_called_once()
        self.measure.assert_not_called()
        manifest = self.manifest()
        self.assertEqual(manifest["executing"], {"python": "wrong fixture version"})
        self.assertIn("runtime pin mismatch", json.dumps(manifest["error"]))

    def test_existing_output_is_rejected_before_verification(self):
        self.out.mkdir()
        marker = self.out / "manifest.json"
        marker.write_bytes(b"previous output")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.input_gate.assert_not_called()
        self.runtime_gate.assert_not_called()
        self.measure.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"previous output")
