"""Pure acceptance fixtures for a staged, source-only historical interface probe."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_source_probe as subject


CONTROL = (("harness/cut-023", 6), ("tack/cut-023-2", 0))
PERSISTENT = (("harness/cut-118", 3), ("tack/cut-118-2", 0))
UNCERTIFIED = "Unbounded volume or empty result without certified separation/contact"
VOLUMES = {"disjoint": 0, "touching": 0, "positive_below_pair_gate": 5e-7,
           "positive_above_pair_gate": 2e-6}


def analytical_report(volume):
    return {"gross_mm3": volume, "operands_unchanged": [True, True], "errors": [],
            "exceeds_pair_threshold": volume > 1e-6, "raw": {"valid": True}}


def uncertified_empty():
    return {"gross_mm3": None, "operands_unchanged": [True, True], "errors": [UNCERTIFIED],
            "exceeds_pair_threshold": None, "raw_dimension": -1,
            "raw_result_type": "TopAbs_ShapeEnum.TopAbs_COMPOUND",
            "raw": {"valid": True, "shape_counts": {"TopAbs_COMPOUND": 1}}}


class SourceProbeTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "062"
        self.design = {"design": "pinned fixture"}
        self.history = {
            # Reversed intentionally so this regression proves argument order comes from the row.
            "native_pairs": [{"pair": [list(key) for key in reversed(CONTROL)], "gross_mm3": 0.0}],
            "errors": [{"pair": [list(key) for key in PERSISTENT], "error": "Invalid OCCT common result"}],
        }
        self.inputs = Mock(return_value=(self.design, self.history))
        self.analytic = Mock(return_value={name: analytical_report(value)
                                          for name, value in VOLUMES.items()})
        self.construct = Mock(side_effect=self.source_pair)
        self.state = Mock(side_effect=lambda operand: {
            "root_type": "TopAbs_SOLID", "free": False, "flags": [[False, True]],
            "sha256": hashlib.sha256(operand.encode()).hexdigest()})
        self.query = Mock(side_effect=[
            uncertified_empty(),
            {"gross_mm3": None, "operands_unchanged": [True, True], "errors": ["Invalid raw OCCT Common"],
             "exceeds_pair_threshold": None, "raw": {"valid": False}},
        ])
        for name, fixture in (("verify_inputs", self.inputs), ("run_analytic_controls", self.analytic),
                              ("construct_source_pair", self.construct), ("operand_state", self.state)):
            self.enterContext(patch.object(subject, name, fixture))
        self.enterContext(patch.object(subject.probe, "observe_common", self.query))

    @staticmethod
    def source_pair(design, first, second):
        operands = tuple(f"{label}[{index}]" for label, index in (first, second))
        setup = [{"key": list(key), "owner_retained": True, "child_is_same": True,
                  "owner_matches_frozen": True, "placement_verified": True,
                  "count": key[1] + 1, "root_type": "TopAbs_SOLID", "free": False}
                 for key in (first, second)]
        return operands, setup

    def report(self, name):
        return json.loads((self.out / name).read_bytes())

    def test_valid_empty_reference_allows_diagnostic_progress_with_volume_still_null(self):
        self.assertEqual(subject.run(self.out), 0)
        self.inputs.assert_called_once()
        self.analytic.assert_called_once()
        self.assertEqual([call.args for call in self.construct.call_args_list],
                         [(self.design, *CONTROL), (self.design, *PERSISTENT)])
        self.assertEqual([call.args for call in self.query.call_args_list], [
            ("tack/cut-023-2[0]", "harness/cut-023[6]"),
            ("harness/cut-118[3]", "tack/cut-118-2[0]"),
        ])
        self.assertTrue(all(call.kwargs == {"known_empty": False} for call in self.query.call_args_list))
        control = self.report("recorded-own-jacket-control.json")
        self.assertEqual(control["status"], "raw-control-passed")
        self.assertIsNone(control["query"]["gross_mm3"])
        self.assertEqual(control["recorded_native"]["gross_mm3"], 0.0)
        self.assertEqual(control["before"], control["after"])
        persistent = self.report("persistent-jacket.json")
        self.assertFalse(persistent["query"]["raw"]["valid"])
        self.assertIsNone(persistent["query"]["gross_mm3"])
        manifest = self.report("manifest.json")
        self.assertEqual(manifest["status"], "diagnostic-completed")
        self.assertIs(manifest["eligible_final_verdict"], False)
        for name in ("analytic-controls.json", "recorded-own-jacket-control.json", "persistent-jacket.json"):
            self.assertEqual(manifest["outputs"][name], hashlib.sha256((self.out / name).read_bytes()).hexdigest())

    def test_failed_analytic_gate_never_constructs_a_historical_operand(self):
        report = {name: analytical_report(volume) for name, volume in VOLUMES.items()}
        report["touching"]["operands_unchanged"][1] = False
        self.analytic.return_value = report
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.report("analytic-controls.json"), report)
        self.assertEqual(self.report("manifest.json")["status"], "failed")
        self.construct.assert_not_called()
        self.query.assert_not_called()

    def test_reference_rejects_invalid_raw_state_positive_volume_and_uncertified_zero(self):
        for failure in ("invalid", "changed", "positive", "fabricated_zero", "extra_error", "nonempty"):
            with self.subTest(failure=failure):
                self.out = self.out.with_name(failure)
                raw = uncertified_empty()
                if failure == "invalid":
                    raw["raw"]["valid"] = False
                elif failure == "changed":
                    raw["operands_unchanged"] = [False, True]
                elif failure == "positive":
                    raw.update(gross_mm3=5e-7, errors=[], exceeds_pair_threshold=False)
                elif failure == "fabricated_zero":
                    raw.update(gross_mm3=0, errors=[], exceeds_pair_threshold=False)
                elif failure == "nonempty":
                    raw["raw"]["shape_counts"]["TopAbs_FACE"] = 1
                else:
                    raw["errors"].append("additional failure")
                self.query.reset_mock(side_effect=True)
                self.query.return_value = raw
                self.construct.reset_mock()
                self.assertNotEqual(subject.run(self.out), 0)
                self.construct.assert_called_once_with(self.design, *CONTROL)
                self.query.assert_called_once()
                self.assertEqual(self.report("recorded-own-jacket-control.json")["query"], raw)
                self.assertFalse((self.out / "persistent-jacket.json").exists())

    def test_recognized_lower_dimensional_contact_may_retain_old_checker_zero(self):
        contact = uncertified_empty()
        contact.update(gross_mm3=0, raw_dimension=2, exceeds_pair_threshold=False, errors=[])
        contact["raw"]["shape_counts"]["TopAbs_FACE"] = 1
        self.query.side_effect = [contact, analytical_report(2e-6)]
        self.assertEqual(subject.run(self.out), 0)
        self.assertEqual(self.report("recorded-own-jacket-control.json")["query"]["gross_mm3"], 0)
        self.assertEqual(self.report("persistent-jacket.json")["query"]["gross_mm3"], 2e-6)
        self.assertTrue(all(call.kwargs == {"known_empty": False} for call in self.query.call_args_list))

    def test_trace_detects_hidden_operand_state_change_and_preserves_query(self):
        starting = self.state.side_effect

        def changed_state(shape):
            sample = starting(shape)
            if self.state.call_count == 4:
                sample["free"] = True
                sample["flags"][0][0] = True
            return sample

        self.state.side_effect = changed_state
        self.assertNotEqual(subject.run(self.out), 0)
        self.query.assert_called_once()
        control = self.report("recorded-own-jacket-control.json")
        self.assertNotEqual(control["before"], control["after"])
        self.assertIsNone(control["query"]["gross_mm3"])
        self.assertFalse((self.out / "persistent-jacket.json").exists())

    def test_unverified_source_occurrence_blocks_even_the_first_historical_query(self):
        def unverified_occurrence(design, first, second):
            pair, setup = self.source_pair(design, first, second)
            setup[0]["child_is_same"] = False
            return pair, setup

        self.construct.side_effect = unverified_occurrence
        self.assertNotEqual(subject.run(self.out), 0)
        self.query.assert_not_called()
        failed = self.report("recorded-own-jacket-control.json")
        self.assertFalse(failed["setup"][0]["child_is_same"])
        self.assertEqual(self.report("manifest.json")["status"], "failed")

    def test_changed_persistent_operand_retains_raw_volume_but_admits_no_numerical_conclusion(self):
        starting = self.state.side_effect

        def changed_persistent(shape):
            sample = starting(shape)
            if self.state.call_count == 8:
                sample["free"] = True
                sample["flags"][0][0] = True
            return sample

        self.state.side_effect = changed_persistent
        self.query.side_effect = [uncertified_empty(), analytical_report(2e-6)]
        subject.run(self.out)
        self.assertEqual(self.query.call_count, 2)
        row = self.report("persistent-jacket.json")
        self.assertEqual(row["query"]["gross_mm3"], 2e-6)
        self.assertNotEqual(row["before"], row["after"])
        self.assertIs(row["numerical_conclusion_eligible"], False)

    def test_unverified_owner_properties_placement_or_index_blocks_first_query(self):
        failures = {"owner_matches_frozen": False, "placement_verified": False,
                    "count": CONTROL[0][1]}
        for field, invalid in failures.items():
            with self.subTest(field=field):
                output = self.out.with_name(field)

                def invalid_setup(design, first, second):
                    pair, setup = self.source_pair(design, first, second)
                    setup[0][field] = invalid
                    return pair, setup

                self.construct.side_effect = invalid_setup
                self.assertNotEqual(subject.run(output), 0)
                self.query.assert_not_called()
                setup = json.loads((output / "recorded-own-jacket-control.json").read_bytes())["setup"]
                self.assertEqual(setup[0]["key"], list(CONTROL[0]))
                self.assertEqual(setup[0][field], invalid)
                self.assertFalse((output / "persistent-jacket.json").exists())

    def test_existing_output_directory_is_not_overwritten(self):
        self.out.mkdir()
        sentinel = self.out / "manifest.json"
        sentinel.write_text("existing attempt")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.inputs.assert_not_called()
        self.assertEqual(sentinel.read_text(), "existing attempt")
