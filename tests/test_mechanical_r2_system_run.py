"""Synthetic boundaries for the registered system production runner."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

try:
    from experiments import mechanical_r2_system_run as runner
except ImportError:
    runner=None

class Freeze(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(runner, "Integrated production guard is absent")

    def fixture(self, directory):
        root=Path(directory)
        (root/'research').mkdir()
        stage='mechanical-system-cad-052'
        (root/'research/registry.json').write_text(json.dumps({'nodes':[{'id':stage,'status':'planned'}]}))
        (root/'source.py').write_text('value=1\n')
        (root/'design.json').write_text(json.dumps({'stage':stage,'source_paths':['source.py'],'cases':['nominal-selected']}))
        paths=['protocol.json','source.py','research/registry.json','design.json']
        config=dict(status='frozen',stage_id=stage,run_id='052-run-01',placement_freeze_path='design.json',
                    cases=['nominal-selected'],commit_required_paths=paths,
                    source_inputs=[{'path':p,'sha256':hashlib.sha256((root/p).read_bytes()).hexdigest()} for p in paths[1:]])
        (root/'protocol.json').write_text(json.dumps({'system_execution':config}))
        self.commit(root,initial=True)
        return root,config

    def commit(self,root,initial=False):
        if initial:subprocess.run(['git','-C',str(root),'init','-q'],check=True,capture_output=True)
        for args in [('add','.'),('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','Frozen fixture')]:
            subprocess.run(['git','-C',str(root),*args],check=True,capture_output=True)

    def amend(self,root,config):
        config['source_inputs']=[dict(path=p,sha256=hashlib.sha256((root/p).read_bytes()).hexdigest()) for p in config['commit_required_paths'] if p!='protocol.json']
        (root/'protocol.json').write_text(json.dumps({'system_execution':config}))
        self.commit(root)

    def test_valid_committed_freeze(self):
        with TemporaryDirectory() as td:
            root,_=self.fixture(td)
            c,s,d=runner.preflight(root,root/'protocol.json')
            self.assertEqual(c['stage_id'],d['stage'])
            self.assertEqual(len(s['inputs']),4)

    def test_edited_source_rejected(self):
        with TemporaryDirectory() as td:
            root,_=self.fixture(td)
            (root/'source.py').write_text('value=2\n')
            with self.assertRaisesRegex(RuntimeError,'committed preregistration'):runner.preflight(root,root/'protocol.json')

    def test_unfrozen_rejected(self):
        with TemporaryDirectory() as td:
            root,c=self.fixture(td)
            c['status']='draft';self.amend(root,c)
            with self.assertRaisesRegex(ValueError,'frozen'):runner.preflight(root,root/'protocol.json')

    def test_unlisted_design_dependency_rejected(self):
        with TemporaryDirectory() as td:
            root,c=self.fixture(td)
            d=json.loads((root/'design.json').read_text());d['source_paths'].append('unfrozen.step')
            (root/'design.json').write_text(json.dumps(d));self.amend(root,c)
            with self.assertRaisesRegex(ValueError,'dependency'):runner.preflight(root,root/'protocol.json')

    def test_mismatched_stage_or_case_rejected(self):
        for field,value in [('stage','other'),('cases',['other'])]:
            with self.subTest(field=field),TemporaryDirectory() as td:
                root,c=self.fixture(td)
                d=json.loads((root/'design.json').read_text());d[field]=value
                (root/'design.json').write_text(json.dumps(d));self.amend(root,c)
                with self.assertRaisesRegex(ValueError,'stage|case'):runner.preflight(root,root/'protocol.json')

    def test_terminal_stage_cannot_execute(self):
        with TemporaryDirectory() as td:
            root,c=self.fixture(td)
            r=json.loads((root/'research/registry.json').read_text());r['nodes'][0]['status']='completed'
            (root/'research/registry.json').write_text(json.dumps(r));self.amend(root,c)
            with self.assertRaisesRegex(ValueError,'planned'):runner.preflight(root,root/'protocol.json')

    def test_duplicate_inputs_rejected(self):
        with TemporaryDirectory() as td:
            root,c=self.fixture(td);c['commit_required_paths'].append('source.py');self.amend(root,c)
            with self.assertRaisesRegex(ValueError,'once'):runner.preflight(root,root/'protocol.json')

    def test_existing_output_rejected_before_preflight(self):
        with TemporaryDirectory() as td:
            with self.assertRaises(FileExistsError):runner.run(Path(td),Path(td)/'absent.json')

if __name__=='__main__':unittest.main()
