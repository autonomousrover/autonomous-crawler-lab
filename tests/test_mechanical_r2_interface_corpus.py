"""Pure gates for the initial frozen source interface corpus."""
from copy import deepcopy
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_interface_corpus as subject


ANALYTIC = {
    "disjoint": (-.01, 0), "touching": (0, 0),
    "positive_below_pair_gate": (.00005, 5e-7), "positive_above_pair_gate": (.0002, 2e-6),
}
POSITIVE = (("PCB8/PCB8-tray", 0), ("dock/PCB8-post0-screw", 0))
REFERENCE = (("harness/cut-023", 6), ("tack/cut-023-2", 0))
PARENT = (("J1524/J1524-tray", 0), ("tack/cut-023-2", 0))
HISTORIC = 0.011918107087989722
UNCERTIFIED = "Unbounded volume or empty result without certified separation/contact"
COMPOUND = "TopAbs_ShapeEnum.TopAbs_COMPOUND"
SOURCE_CASES = {"pcb8-positive": POSITIVE, "own-jacket-reference": REFERENCE, "j1524-full-parent": PARENT}
REAL_CONSTRUCT_SOURCE_PAIR = subject.construct_source_pair


@dataclass(eq=False)
class Operand:
    case: str
    side: int
    coordinate: tuple
    local: bool = False
    root: str = "TopAbs_SOLID"
    free: bool = False


def payload(case):
    return f"native BREP for {case}".encode()


def raw_query(case, volume, *, valid=True, dimension=None, errors=()):
    if dimension is None:
        dimension = 3 if volume and volume > 0 else -1
    counts = {"TopAbs_COMPOUND": 1}
    if dimension == 3:
        counts["TopAbs_SOLID"] = 1
    return {
        "raw": {"valid": valid, "shape_counts": counts, "fingerprint": hashlib.sha256(payload(case)).hexdigest()},
        "raw_result_type": COMPOUND,
        "raw_dimension": dimension,
        "gross_mm3": volume,
        "exceeds_pair_threshold": None if volume is None else volume > 1e-6,
        "operands_unchanged": [True, True],
        "errors": list(errors),
    }


def placement(delta):
    return {"pass": True, "valid": True, "requested_translation": True,
            "shared_topology": True, "exact_inverse": True, "input_unchanged": True, "datum_mm": list(delta),
            "residual": {"volume_mm3": 0, "centre_mm": 0, "bounds_mm": 0, "inertia_mm5": 0},
            "limits": {"volume_mm3": 1e-7, "centre_mm": 1e-6, "bounds_mm": 1e-6, "inertia_mm5": 1e-7}}


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "064"
        self.design = {"pinned": "fixture"}
        self.history = {
            "native_pairs": [
                {"pair": [list(key) for key in POSITIVE], "gross_mm3": HISTORIC},
                {"pair": [list(key) for key in reversed(REFERENCE)], "gross_mm3": 0.0},
            ],
            "errors": [{"pair": [list(key) for key in PARENT], "error": "Invalid OCCT common result"}],
        }
        self.constructed = {}
        self.verify = self.enterContext(patch.object(subject.source, "verify_inputs",
                                                     return_value=(self.design, self.history)))
        self.analytic = self.enterContext(patch.object(subject, "construct_analytic_pair",
                                                       side_effect=self.analytic_pair))
        self.native = self.enterContext(patch.object(subject, "construct_source_pair",
                                                     side_effect=self.source_pair))
        self.state = self.enterContext(patch.object(subject, "operand_state", side_effect=self.operand_state))
        self.pose = self.enterContext(patch.object(subject.support, "pose", side_effect=lambda delta: tuple(delta)))
        self.locate = self.enterContext(patch.object(subject.support, "locate", side_effect=self.relocate))
        self.query = self.enterContext(patch.object(subject.source.probe, "observe_common",
                                                    side_effect=self.observe))
        self.serialize = self.enterContext(patch.object(subject, "serialize_result", side_effect=payload))

    def new_pair(self, case):
        pair = (Operand(case, 0, (31, 40, 79), free=False),
                Operand(case, 1, (32, 40, 79), free=True))
        self.assertNotIn(case, self.constructed)
        self.constructed[case] = pair
        return pair

    def analytic_pair(self, name, penetration):
        self.assertEqual(penetration, ANALYTIC[name][0])
        return self.new_pair(f"analytic-{name}")

    def source_pair(self, design, first, second):
        self.assertIs(design, self.design)
        case, = (name for name, keys in SOURCE_CASES.items() if keys == (first, second))
        pair = self.new_pair(case)
        setup = [
            {"key": list(key), "owner_retained": True, "child_is_same": True,
             "owner_matches_frozen": True, "placement_verified": True,
             "root_type": operand.root, "free": operand.free, "count": key[1] + 1}
            for key, operand in zip((first, second), pair, strict=True)
        ]
        return pair, setup

    @staticmethod
    def operand_state(operand):
        com = list(operand.coordinate)
        return {
            "root_type": operand.root, "free": operand.free, "flags": [[operand.free, True]],
            "sha256": hashlib.sha256(repr(operand).encode()).hexdigest(),
            "properties": {"valid": True, "volume_mm3": 1, "com_mm": com,
                           "bounds_mm": [com, [value + 1 for value in com]],
                           "central_inertia_mm5": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
        }

    def relocate(self, shape, transform, delta):
        self.assertEqual(transform, (-32, -40, -79))
        self.assertEqual(tuple(delta), transform)
        coord = tuple(a+b for a,b in zip(shape.coordinate, delta, strict=True))
        return replace(shape, local=True, coordinate=coord), placement(delta)

    def observe(self, first, second, *, known_empty, retained):
        self.assertEqual(first.case, second.case)
        self.assertTrue(first.local and second.local)
        self.assertEqual((first.side, second.side),
                         (1, 0) if first.case == "own-jacket-reference" else (0, 1))
        self.assertEqual(retained, [])
        retained.append(first.case)
        if first.case.startswith("analytic-"):
            volume = ANALYTIC[first.case.removeprefix("analytic-")][1]
            self.assertIs(known_empty, volume == 0)
            return raw_query(first.case, volume)
        self.assertIs(known_empty, False)
        if first.case == "pcb8-positive":
            return raw_query(first.case, HISTORIC)
        if first.case == "own-jacket-reference":
            return raw_query(first.case, None, errors=[UNCERTIFIED])
        return raw_query(first.case, None, valid=False, dimension=3, errors=["ValueError: Invalid raw OCCT Common"])

    def report(self, name="manifest", out=None):
        return json.loads(((out or self.out) / f"{name}.json").read_bytes())

    def assert_case_stopped(self, case, out=None):
        output = out or self.out
        self.assertEqual(self.report(out=output)["status"], "failed")
        if case != "j1524-full-parent":
            self.assertFalse((output / "j1524-full-parent.json").exists())

    def test_fixed_corpus_keeps_raw_parent_failure_and_reference_null(self):
        self.assertEqual(subject.run(self.out), 0)
        expected = [f"analytic-{name}" for name in ANALYTIC] + list(SOURCE_CASES)
        self.assertEqual([call.args[0].case for call in self.query.call_args_list], expected)
        self.assertEqual([call.args[1:] for call in self.native.call_args_list], list(SOURCE_CASES.values()))
        self.assertEqual(set(self.constructed), set(expected))
        self.assertIsNot(self.constructed["own-jacket-reference"][1], self.constructed["j1524-full-parent"][1])
        manifest = self.report()
        self.assertEqual(manifest["unit_order"], expected)
        self.assertEqual(manifest["status"], "diagnostic-completed")
        self.assertIs(manifest["eligible_final_verdict"], False)
        for case in expected:
            row = self.report(case)
            artifact = row["raw_common_brep"]
            self.assertEqual((self.out / artifact["path"]).read_bytes(), payload(case))
            self.assertEqual(artifact["sha256"], manifest["outputs"][artifact["path"]])
            self.assertIs(row["eligible_final_verdict"], False)
        for name, (_, volume) in ANALYTIC.items():
            self.assertEqual(self.report(f"analytic-{name}")["query"]["gross_mm3"], volume)
        self.assertEqual(self.report("pcb8-positive")["query"]["gross_mm3"], HISTORIC)
        self.assertIsNone(self.report("own-jacket-reference")["query"]["gross_mm3"])
        parent = self.report("j1524-full-parent")
        self.assertFalse(parent["query"]["raw"]["valid"])
        self.assertIsNone(parent["query"]["gross_mm3"])
        self.assertIs(parent["numerical_conclusion_eligible"], False)

    def test_frozen_input_failure_stops_before_any_geometry(self):
        self.verify.side_effect = ValueError("input gate failed")
        self.assertNotEqual(subject.run(self.out), 0)
        self.analytic.assert_not_called()
        self.native.assert_not_called()
        self.query.assert_not_called()
        self.assertIn("input gate failed", self.report()["error"])

    def test_wrong_analytic_root_blocks_first_target_query(self):
        def wrong_root(name, penetration):
            pair = self.analytic_pair(name, penetration)
            pair[0].root = "TopAbs_COMPOUND"
            return pair

        self.analytic.side_effect = wrong_root
        self.assertNotEqual(subject.run(self.out), 0)
        self.native.assert_not_called()
        self.query.assert_not_called()
        self.assert_case_stopped("analytic-disjoint")

    def test_analytic_wrong_threshold_blocks_historical_cases(self):
        def wrong_gate(first, second, **options):
            observed = self.observe(first, second, **options)
            if first.case == "analytic-positive_below_pair_gate":
                observed["exceeds_pair_threshold"] = True
            return observed

        self.query.side_effect = wrong_gate
        self.assertNotEqual(subject.run(self.out), 0)
        self.native.assert_not_called()
        self.assertTrue(self.report("analytic-positive_below_pair_gate")["query"]["exceeds_pair_threshold"])

    def test_frozen_owner_or_native_identity_failure_blocks_pcb8_query(self):
        for defect in ("child_is_same", "owner_matches_frozen", "placement_verified"):
            with self.subTest(defect=defect):
                output = self.out.with_name(defect)
                self.constructed.clear()

                def bad_source(design, first, second):
                    pair, setup = self.source_pair(design, first, second)
                    setup[0][defect] = False
                    return pair, setup

                self.native.side_effect = bad_source
                self.query.reset_mock()
                self.assertNotEqual(subject.run(output), 0)
                self.assertEqual(self.query.call_count, 4)
                self.assertFalse(self.report("pcb8-positive", output)["setup"][0][defect])
                self.assert_case_stopped("pcb8-positive", output)

    def test_bad_placement_or_source_mutation_blocks_pcb8_query(self):
        for defect in ("inverse", "original_mutation"):
            with self.subTest(defect=defect):
                output = self.out.with_name(defect)
                self.constructed.clear()

                def bad_locate(shape, transform, delta):
                    moved, proof = self.relocate(shape, transform, delta)
                    if shape.case == "pcb8-positive":
                        if defect == "inverse":
                            proof["exact_inverse"] = False
                        else:
                            shape.free = not shape.free
                    return moved, proof

                self.locate.side_effect = bad_locate
                self.query.reset_mock()
                self.assertNotEqual(subject.run(output), 0)
                self.assertEqual(self.query.call_count, 4)
                row = self.report("pcb8-positive", output)
                if defect == "inverse":
                    self.assertFalse(row["placement"][0]["exact_inverse"])
                else:
                    self.assertNotEqual(row["original_before"], row["original_after_placement"])
                self.assert_case_stopped("pcb8-positive", output)

    def test_missing_or_mismatched_retained_common_blocks_progress(self):
        for defect in ("missing", "mismatch"):
            with self.subTest(defect=defect):
                output = self.out.with_name(defect)
                self.constructed.clear()

                def bad_retention(first, second, **options):
                    observed = self.observe(first, second, **options)
                    if first.case == "pcb8-positive":
                        if defect == "missing":
                            options["retained"].clear()
                        else:
                            observed["raw"]["fingerprint"] = "0" * 64
                    return observed

                self.query.side_effect = bad_retention
                self.assertNotEqual(subject.run(output), 0)
                row = self.report("pcb8-positive", output)
                self.assertEqual(row["query"]["gross_mm3"], HISTORIC)
                self.assertIs(row["numerical_conclusion_eligible"], False)
                if defect == "mismatch":
                    self.assertEqual((output / row["raw_common_brep"]["path"]).read_bytes(), payload("pcb8-positive"))
                self.assert_case_stopped("pcb8-positive", output)

    def test_invalid_uncertified_or_changed_pcb8_measurement_blocks_jacket(self):
        tol = 1e-7 + 1e-6 * HISTORIC
        alternatives = {
            "invalid": raw_query("pcb8-positive", None, valid=False, dimension=3,
                                 errors=["ValueError: Invalid raw OCCT Common"]),
            "uncertified": raw_query("pcb8-positive", None, errors=[UNCERTIFIED]),
            "subthreshold": raw_query("pcb8-positive", 5e-7),
            "materially_changed": raw_query("pcb8-positive", HISTORIC + 1.01 * tol),
        }
        for defect, report in alternatives.items():
            with self.subTest(defect=defect):
                output = self.out.with_name(defect)
                self.constructed.clear()

                def bad_positive(first, second, **options):
                    observed = self.observe(first, second, **options)
                    return report if first.case == "pcb8-positive" else observed

                self.query.side_effect = bad_positive
                self.assertNotEqual(subject.run(output), 0)
                self.assertEqual(self.report("pcb8-positive", output)["query"], report)
                self.assertFalse((output / "own-jacket-reference.json").exists())
                self.assert_case_stopped("pcb8-positive", output)

    def test_positive_within_preservation_tolerance_allows_later_cases(self):
        volume = HISTORIC + .99 * (1e-7 + 1e-6 * HISTORIC)

        def near_positive(first, second, **options):
            observed = self.observe(first, second, **options)
            return raw_query(first.case, volume) if first.case == "pcb8-positive" else observed

        self.query.side_effect = near_positive
        self.assertEqual(subject.run(self.out), 0)
        self.assertEqual(self.report("pcb8-positive")["query"]["gross_mm3"], volume)
        self.assertIn("j1524-full-parent", self.report()["unit_order"])

    def test_old_checker_positive_cannot_override_post_query_operand_mutation(self):
        def changed_operand(first, second, **options):
            observed = self.observe(first, second, **options)
            if first.case == "pcb8-positive":
                first.free = not first.free
            return observed

        self.query.side_effect = changed_operand
        self.assertNotEqual(subject.run(self.out), 0)
        row = self.report("pcb8-positive")
        self.assertEqual(row["query"]["gross_mm3"], HISTORIC)
        self.assertNotEqual(row["local_before"], row["local_after"])
        self.assertIs(row["numerical_conclusion_eligible"], False)
        self.assert_case_stopped("pcb8-positive")

    def test_unexpected_jacket_volume_is_preserved_but_blocks_parent(self):
        def changed_jacket(first, second, **options):
            observed = self.observe(first, second, **options)
            return raw_query(first.case, 5e-7) if first.case == "own-jacket-reference" else observed

        self.query.side_effect = changed_jacket
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.report("own-jacket-reference")["query"]["gross_mm3"], 5e-7)
        self.assert_case_stopped("own-jacket-reference")

    def test_real_jacket_factory_rejects_owner_central_inertia_drift(self):
        for inertia_drift in (0, 1e-3):
            with self.subTest(inertia_drift=inertia_drift):
                self.constructed.clear()
                pair, setup = self.source_pair(self.design, *REFERENCE)
                for row, operand in zip(setup, pair, strict=True):
                    properties = self.operand_state(operand)["properties"]
                    row.update(owner_properties=deepcopy(properties),
                               frozen_owner_properties=deepcopy(properties))
                setup[0]["owner_properties"]["central_inertia_mm5"][0][0] += inertia_drift
                with patch.object(subject.source, "construct_source_pair",
                                  return_value=(pair, setup)) as delegated:
                    selected, receipts = REAL_CONSTRUCT_SOURCE_PAIR(self.design, *REFERENCE)
                delegated.assert_called_once_with(self.design, *REFERENCE)
                self.assertIs(selected, pair)
                self.assertIs(receipts, setup)
                self.assertEqual(receipts[0]["owner_properties"]["bounds_mm"],
                                 receipts[0]["frozen_owner_properties"]["bounds_mm"])
                self.assertEqual(receipts[0]["owner_properties"]["volume_mm3"],
                                 receipts[0]["frozen_owner_properties"]["volume_mm3"])
                self.assertIs(receipts[0]["owner_matches_frozen"], inertia_drift == 0)
                self.assertIs(receipts[1]["owner_matches_frozen"], True)

    def test_existing_output_stays_untouched(self):
        self.out.mkdir()
        prior = self.out / "manifest.json"
        prior.write_text("keep this attempt")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.verify.assert_not_called()
        self.query.assert_not_called()
        self.assertEqual(prior.read_text(), "keep this attempt")
