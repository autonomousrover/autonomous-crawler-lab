"""Pure scope and evidence checks for the standalone frozen PCB8 query."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments import mechanical_r2_interface_corpus as core
from experiments import mechanical_r2_source_positive_probe as subject


PCB8 = (("PCB8/PCB8-tray", 0), ("dock/PCB8-post0-screw", 0))
HISTORIC_MM3 = 0.011918107087989722
EXTRA_INPUTS = (
    "experiments/mechanical_r2_pair_local_probe.py",
    "experiments/mechanical_r2_interface_corpus.py",
    "experiments/mechanical_r2_source_positive_probe.py",
)


class SourcePositiveProbeTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "065"
        self.design = {"fixture": "verified frozen descriptor"}
        self.history = {
            "native_pairs": [{"pair": [list(key) for key in reversed(PCB8)],
                              "gross_mm3": HISTORIC_MM3}],
        }
        self.input_hashes = {path: hashlib.sha256(path.encode()).hexdigest()
                             for path in core.source.SOURCE_PATHS}
        self.frozen_hashes = {f"frozen/{index}": hashlib.sha256(str(index).encode()).hexdigest()
                              for index in range(30)}
        self.verify = self.enterContext(patch.object(core.source, "verify_inputs",
                                                     side_effect=self.verified_inputs))
        self.case = self.enterContext(patch.object(core, "run_case"))
        self.analytic = self.enterContext(patch.object(core, "construct_analytic_pair",
                                                       side_effect=AssertionError("Unexpected analytic")))
        self.corpus = self.enterContext(patch.object(core, "run",
                                                     side_effect=AssertionError("Unexpected full corpus")))

    def verified_inputs(self, manifest):
        manifest["inputs"].update(self.input_hashes)
        manifest["frozen_input_hashes"] = self.frozen_hashes.copy()
        return self.design, self.history

    def saved_manifest(self):
        manifest = json.loads((self.out / "manifest.json").read_bytes())
        self.assertIs(manifest["eligible_final_verdict"], False)
        self.assertEqual(manifest["qualification"], "standalone-source-context")
        self.assertEqual(manifest["stage064_analytic_gate"], "failed-not-replaced")
        return manifest

    def test_failed_source_verification_never_queries_geometry(self):
        self.verify.side_effect = ValueError("frozen source hash mismatch")
        self.assertEqual(subject.run(self.out), 1)
        self.verify.assert_called_once()
        self.case.assert_not_called()
        manifest = self.saved_manifest()
        self.assertEqual(manifest["status"], "failed")
        self.assertEqual(manifest["unit_order"], [])
        self.assertIn("frozen source hash mismatch", json.dumps(manifest["error"]))

    def test_only_exact_pcb8_case_runs_after_complete_input_verification(self):
        def observe_case(out, manifest, name, design, history, *, keys):
            self.verify.assert_called_once()
            self.assertEqual(out, self.out)
            self.assertEqual(name, "pcb8-positive")
            self.assertIs(design, self.design)
            self.assertIs(history, self.history)
            self.assertEqual(keys, PCB8)
            self.assertEqual(manifest["frozen_input_hashes"], self.frozen_hashes)
            expected = {**self.input_hashes}
            for path in EXTRA_INPUTS:
                expected[path] = hashlib.sha256((core.source.probe.ROOT / path).read_bytes()).hexdigest()
            self.assertEqual(len(expected), 11)
            self.assertEqual(manifest["inputs"], expected)
            core.source.save_report(out, manifest, name, {"status": "control-passed"})

        self.case.side_effect = observe_case
        self.assertEqual(subject.run(self.out), 0)
        self.case.assert_called_once()
        self.analytic.assert_not_called()
        self.corpus.assert_not_called()
        manifest = self.saved_manifest()
        self.assertEqual(manifest["status"], "diagnostic-completed")
        self.assertEqual(manifest["unit_order"], ["pcb8-positive"])
        self.assertEqual(manifest["pcb8_expected_gross_mm3"], HISTORIC_MM3)
        self.assertEqual(manifest["pcb8_preservation_limit_mm3"], 1e-7 + 1e-6 * HISTORIC_MM3)

    def test_failed_case_retains_partial_native_report_and_returns_failure(self):
        raw_report = {"status": "failed", "gross_mm3": None, "raw": {"valid": False}}

        def failed_case(out, manifest, name, *_args, **_kwargs):
            core.source.save_report(out, manifest, name, raw_report)
            raise ValueError("Invalid OCCT common result")

        self.case.side_effect = failed_case
        self.assertEqual(subject.run(self.out), 1)
        self.case.assert_called_once()
        manifest = self.saved_manifest()
        self.assertEqual(manifest["status"], "failed")
        self.assertEqual(manifest["unit_order"], ["pcb8-positive"])
        self.assertIn("Invalid OCCT common result", json.dumps(manifest["error"]))
        report = (self.out / "pcb8-positive.json").read_bytes()
        self.assertEqual(json.loads(report), raw_report)
        self.assertEqual(manifest["outputs"]["pcb8-positive.json"], hashlib.sha256(report).hexdigest())

    def test_existing_output_is_rejected_before_verification_or_query(self):
        self.out.mkdir()
        prior = self.out / "manifest.json"
        prior.write_bytes(b"prior output")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.verify.assert_not_called()
        self.case.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [prior])
        self.assertEqual(prior.read_bytes(), b"prior output")
