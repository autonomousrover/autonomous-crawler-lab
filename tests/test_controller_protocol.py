"""Behavioral experiment invariants; no ESP32 hardware or network is operated."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class ControllerProtocolTests(unittest.TestCase):
    def test_protocol_experiment_preserves_failure_cases_and_timing(self):
        with tempfile.TemporaryDirectory() as directory:
            run=subprocess.run(['node',str(ROOT/'experiments/controller_protocol.mjs'),'--output',directory],cwd=ROOT,text=True,capture_output=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            output=Path(directory)
            summary=json.loads((output/'summary.json').read_text())
            self.assertTrue(summary['all_acceptance_checks_passed'])
            cases={s['id']:s for s in summary['scenarios']}
            self.assertEqual(set(cases),{'startup','neutral-synchronization','throttle-and-release','link-loss',
                                        'late-receive','physical-stop','soft-stop','invalid-traffic'})
            self.assertEqual(cases['link-loss']['result']['timeout_at_ms'],3250)
            self.assertEqual(cases['late-receive']['result']['state'],'timeout')
            self.assertFalse(cases['physical-stop']['result']['permit_after_reclose'])
            self.assertTrue(cases['soft-stop']['result']['permit'])
            self.assertEqual(cases['soft-stop']['result']['esc_us'],1500)
            manifest=json.loads((output/'run-manifest.json').read_text())
            for path,digest in manifest['input_sha256'].items():
                self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),digest,path)
            rows=list(csv.DictReader((output/'events.csv').read_text().splitlines()))
            self.assertTrue(any(r['scenario']=='link-loss' and r['state']=='timeout' for r in rows))

    def test_archived_model_matches_recorded_origin_hash(self):
        provenance=json.loads((ROOT/'fixtures/controller/SOURCE.json').read_text())
        self.assertEqual(hashlib.sha256((ROOT/'fixtures/controller/control-model.mjs').read_bytes()).hexdigest(),provenance['sha256'])


if __name__=='__main__':
    unittest.main()
