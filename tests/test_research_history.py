"""Integration checks for the source-backed imported research register."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
DOCS_URL='https://github.com/pwdel/autonomous-crawler-docs'


def docs_source_args():
    checkout=Path(os.environ.get('CRAWLER_DOCS_REPO',ROOT.parent/'autonomous-crawler')).resolve()
    if not checkout.is_dir():
        raise FileNotFoundError('Documentation checkout required; set CRAWLER_DOCS_REPO: '+str(checkout))
    return ['--source-repo',DOCS_URL+'='+str(checkout)]


class ResearchHistoryTests(unittest.TestCase):
    def test_registered_history_and_snapshot_evidence(self):
        result=subprocess.run([sys.executable,str(ROOT/'scripts/check_research.py'),*docs_source_args()],cwd=ROOT,text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        report=json.loads(result.stdout)
        self.assertGreaterEqual(report['nodes'],16)
        self.assertGreater(report['verified_artifacts'],200)
        self.assertGreaterEqual(report['covered_sources'],15)

    def test_executed_and_planned_evidence_stay_separate(self):
        registry=json.loads((ROOT/'research/registry.json').read_text())
        required={'measure-platform','bench-drive-stop','measure-energy-solar',
                  'evaluate-perception','survey-wireless','supervised-route-trial'}
        self.assertTrue(required<={n['id'] for n in registry['nodes']})
        # These nodes may progress into real experiments without breaking history CI.
        still_planned=[n for n in registry['nodes'] if n['id'] in required and n['status']=='planned']
        self.assertTrue(all(n['evidence_kind']=='planned' for n in still_planned))
        mechanic=next(n for n in registry['nodes'] if n['id']=='lab-mechanics-v1')
        self.assertEqual(next(s['version'] for s in mechanic['software'] if s['name']=='mujoco'),'4.0.1')
        notebook=(ROOT/mechanic['notebook']).read_text()
        self.assertIn('rollback',notebook)
        self.assertIn('not a preregistration',notebook)


if __name__=='__main__':
    unittest.main()
