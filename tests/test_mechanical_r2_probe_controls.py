"""Pure acceptance tests for the bounded 059 native controls entry point."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_interface_probe as probe
from experiments import mechanical_r2_probe_controls as successor


LOCK_PATH = "configs/mechanical-r2/cad-requirements-lock.txt"
SOURCE_PATHS = (
    "experiments/mechanical_r2_interface_probe.py",
    "experiments/mechanical_r2_probe_controls.py",
    LOCK_PATH,
)
THREADS = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
VOLUMES = {"disjoint": 0, "touching": 0,
           "positive_below_pair_gate": 5e-7, "positive_above_pair_gate": 2e-6}


def read_report(output, name):
    return json.loads((output / name).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def face(surface, seams):
    return {"shape_type": "TopAbs_FACE", "surface": surface, "seam_occurrences": seams}


def geometry_reports():
    return (
        {"valid": True, "subshapes": [face("GeomAbs_Plane", []) for _ in range(6)]},
        {"valid": True, "subshapes": [face("GeomAbs_Cylinder", [[0, 1]]),
                                     face("GeomAbs_Plane", []), face("GeomAbs_Plane", [])]},
    )


def analytic_reports():
    return {
        name: {"expected_mm3": volume, "agrees": True,
               "observed": {"gross_mm3": volume, "errors": [], "operands_unchanged": [True, True],
                            "exceeds_pair_threshold": volume > 1e-6}}
        for name, volume in VOLUMES.items()
    }


class ControlsOnlyTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.output = Path(directory) / "059"
        self.box_report, self.cylinder_report = geometry_reports()
        self.controls_report = analytic_reports()
        self.box = Mock(return_value="box")
        self.cylinder = Mock(return_value="cylinder")
        self.import_step = Mock(side_effect=AssertionError("controls must not import STEP"))
        self.export_step = Mock(side_effect=AssertionError("controls must not export STEP"))
        self.enterContext(patch.dict(sys.modules, {"build123d": SimpleNamespace(
            Box=self.box, Cylinder=self.cylinder, import_step=self.import_step,
            export_step=self.export_step)}))
        self.inspect = self.enterContext(patch.object(
            probe, "inspect_shape",
            side_effect={"box": self.box_report, "cylinder": self.cylinder_report}.__getitem__))
        self.controls = self.enterContext(
            patch.object(probe, "controls", return_value=self.controls_report))
        self.reconstruct = self.enterContext(patch.object(
            probe, "source_solid", side_effect=AssertionError("controls must not reconstruct a source")))
        self.enterContext(patch.dict(os.environ, THREADS))
        self.python_version = self.enterContext(
            patch.object(successor.platform, "python_version", return_value="3.11.15"))
        self.pins = dict(row.split("==") for row in (probe.ROOT / LOCK_PATH).read_text().splitlines())
        self.version = self.enterContext(
            patch.object(successor.metadata, "version", side_effect=self.pins.__getitem__))

    def assert_no_expensive_geometry(self):
        self.import_step.assert_not_called()
        self.export_step.assert_not_called()
        self.reconstruct.assert_not_called()

    def test_writes_individually_hashed_raw_reports_and_terminal_identity(self):
        self.assertEqual(successor.run(self.output), 0)
        self.box.assert_called_once_with(1, 1, 1)
        self.cylinder.assert_called_once_with(1, 1)
        self.assertEqual([call.args for call in self.inspect.call_args_list], [("box",), ("cylinder",)])
        self.controls.assert_called_once_with()
        self.assertEqual({call.args[0] for call in self.version.call_args_list}, set(self.pins))
        manifest = read_report(self.output, "manifest.json")
        self.assertEqual(manifest["status"], "controls-passed")
        self.assertIs(manifest["eligible_final_verdict"], False)
        self.assertEqual(manifest["executing"]["python"], "3.11.15")
        self.assertEqual(manifest["executing"]["thread_env"], THREADS)
        for path in SOURCE_PATHS:
            self.assertEqual(manifest["inputs"][path], digest(probe.ROOT / path))
        started = datetime.fromisoformat(manifest["started_at"])
        finished = datetime.fromisoformat(manifest["finished_at"])
        self.assertIsNotNone(started.utcoffset())
        self.assertIsNotNone(finished.utcoffset())
        self.assertLessEqual(started, finished)
        for name in ("box.json", "cylinder.json", "controls.json"):
            self.assertEqual(manifest["outputs"][name], digest(self.output / name))
        self.assertEqual(read_report(self.output, "box.json"), self.box_report)
        self.assertEqual(read_report(self.output, "cylinder.json"), self.cylinder_report)
        self.assertEqual(read_report(self.output, "controls.json"), self.controls_report)
        self.assert_no_expensive_geometry()

    def test_qualified_surface_labels_are_accepted_and_preserved_verbatim(self):
        for report in (self.box_report, self.cylinder_report):
            for row in report["subshapes"]:
                row["surface"] = "GeomAbs_SurfaceType." + row["surface"]
        self.assertEqual(successor.run(self.output), 0)
        self.assertEqual(read_report(self.output, "box.json"), self.box_report)
        self.assertEqual(read_report(self.output, "cylinder.json"), self.cylinder_report)
        self.assertEqual(read_report(self.output, "manifest.json")["status"], "controls-passed")
        self.assert_no_expensive_geometry()

    def test_wrong_locked_package_fails_before_any_geometry(self):
        name = next(reversed(self.pins))
        self.pins[name] = "0.invalid"
        self.assertNotEqual(successor.run(self.output), 0)
        self.box.assert_not_called()
        self.cylinder.assert_not_called()
        self.controls.assert_not_called()
        manifest = read_report(self.output, "manifest.json")
        self.assertEqual(manifest["status"], "failed")
        self.assertIn(name, manifest["error"])
        self.assertIs(manifest["eligible_final_verdict"], False)
        self.assert_no_expensive_geometry()

    def test_wrong_python_fails_before_any_geometry(self):
        self.python_version.return_value = "3.11.14"
        self.assertNotEqual(successor.run(self.output), 0)
        self.box.assert_not_called()
        self.cylinder.assert_not_called()
        self.controls.assert_not_called()
        manifest = read_report(self.output, "manifest.json")
        self.assertEqual(manifest["status"], "failed")
        self.assertIn("3.11.15", manifest["error"])
        self.assert_no_expensive_geometry()

    def test_shape_exception_retains_finished_and_failed_unit_reports(self):
        self.inspect.side_effect = [self.box_report, RuntimeError("cylinder inspection failed")]
        self.assertNotEqual(successor.run(self.output), 0)
        self.controls.assert_not_called()
        self.assertEqual(read_report(self.output, "box.json"), self.box_report)
        self.assertIn("cylinder inspection failed", read_report(self.output, "cylinder.json")["error"])
        manifest = read_report(self.output, "manifest.json")
        self.assertEqual(manifest["status"], "failed")
        self.assertEqual(set(manifest["outputs"]), {"box.json", "cylinder.json"})
        self.assertFalse((self.output / "controls.json").exists())
        self.assert_no_expensive_geometry()

    def test_periodic_face_without_seam_fails_before_boolean_controls(self):
        self.cylinder_report["subshapes"][0]["seam_occurrences"] = []
        self.assertNotEqual(successor.run(self.output), 0)
        self.controls.assert_not_called()
        self.assertEqual(read_report(self.output, "cylinder.json"), self.cylinder_report)
        self.assertEqual(read_report(self.output, "manifest.json")["status"], "failed")
        self.assert_no_expensive_geometry()

    def test_incomplete_or_inconsistent_controls_retain_raw_observations(self):
        for failure in ("missing", "reported_disagreement", "incorrect_volume", "mutated_operand", "wrong_gate"):
            with self.subTest(failure=failure):
                output = self.output.with_name(failure)
                raw = analytic_reports()
                below = raw["positive_below_pair_gate"]
                if failure == "missing":
                    raw.pop("touching")
                elif failure == "reported_disagreement":
                    below["agrees"] = False
                elif failure == "incorrect_volume":
                    below["observed"]["gross_mm3"] = 0
                elif failure == "mutated_operand":
                    below["observed"]["operands_unchanged"][0] = False
                else:
                    below["observed"]["exceeds_pair_threshold"] = True
                self.controls.return_value = raw

                self.assertNotEqual(successor.run(output), 0)
                self.assertEqual(read_report(output, "controls.json"), raw)
                manifest = read_report(output, "manifest.json")
                self.assertEqual(manifest["status"], "failed")
                self.assertIs(manifest["eligible_final_verdict"], False)
                self.assertEqual(manifest["outputs"]["controls.json"], digest(output / "controls.json"))
                self.assert_no_expensive_geometry()

    def test_existing_directory_is_rejected_without_touching_its_contents(self):
        self.output.mkdir()
        sentinel = self.output / "manifest.json"
        sentinel.write_text("earlier attempt")
        with self.assertRaises(FileExistsError):
            successor.run(self.output)
        self.assertEqual(sentinel.read_text(), "earlier attempt")
        self.assertEqual(set(self.output.iterdir()), {sentinel})
        self.box.assert_not_called()
        self.assert_no_expensive_geometry()
