"""Lossless supplemental transport, independent of numerical/CAD production."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts/prepare_solar_web_transport.py'


class SolarWebTransportTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.is_file(),'Lossless solar transport builder is missing')
        spec=importlib.util.spec_from_file_location('solar_transport',SCRIPT)
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        for index,path in enumerate(self.module.artifact_paths()):
            target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((b'glTF\0binary\xff\x00'+bytes([index])*64) if path.endswith('.glb') else b'ISO-10303-21;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n' if path.endswith('.step') else (json.dumps({'objects':[{'vertices':[[.1,index,-.025]],'triangles':[[0,0,0]]}]},indent=2)+'\n').encode())
        extra=self.root/'results/solar-routed-clearance/revision-P126-camera100-upright/printed/native-part.step';extra.parent.mkdir(parents=True,exist_ok=True);extra.write_bytes(b'Exact extra printed STEP bytes\n')
        untouched=self.root/'results/solar-packaging/C0/base.step';untouched.parent.mkdir(parents=True,exist_ok=True);untouched.write_bytes(b'Old C0 bytes unchanged')
        (self.root/'scripts').mkdir();shutil.copyfile(SCRIPT,self.root/'scripts/prepare_solar_web_transport.py')
        def git(*args):return subprocess.check_output(['git',*args],cwd=self.root,text=True).strip()
        git('init','-q');git('add','.');git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','Synthetic immutable native artifacts')
        self.source=git('rev-parse','HEAD')
        self.paths=self.module.artifact_paths(self.root,self.source)

    def test_reproducible_gzip_preserves_exact_git_bytes_and_original_files(self):
        before={path:(self.root/path).read_bytes() for path in self.paths}
        manifest=self.module.prepare(self.root,self.source)
        self.assertEqual(len(manifest['files']),37);self.assertEqual(manifest['case_count'],12)
        self.assertEqual(manifest['source_commit'],self.source)
        self.assertEqual(manifest['encoding']['gzip_mtime'],0)
        for entry in manifest['files']:
            original=before[entry['original_path']];compressed=(self.root/entry['compressed_path']).read_bytes()
            self.assertEqual(gzip.decompress(compressed),original)
            self.assertEqual(compressed[4:8],b'\0'*4)
            self.assertEqual(entry['original_sha256'],hashlib.sha256(original).hexdigest())
            self.assertEqual(entry['compressed_sha256'],hashlib.sha256(compressed).hexdigest())
            self.assertEqual(entry['original_bytes'],len(original));self.assertEqual(entry['compressed_bytes'],len(compressed))
            self.assertEqual((self.root/entry['original_path']).read_bytes(),original)
        self.assertFalse((self.root/'results/solar-packaging/C0/base.step.gz').exists())
        self.assertEqual((self.root/'results/solar-packaging/C0/base.step').read_bytes(),b'Old C0 bytes unchanged')
        path=self.root/'results/solar-web-transport/manifest.json';first=path.read_bytes()
        self.assertEqual(self.module.prepare(self.root,self.source),manifest)
        self.assertEqual(path.read_bytes(),first)

    def test_changed_original_and_preexisting_unrelated_output_are_not_overwritten(self):
        first=self.module.artifact_paths()[0];target=self.root/first;target.write_bytes(b'Changed working original')
        with self.assertRaisesRegex(ValueError,'snapshot|Original'):self.module.prepare(self.root,self.source)
        self.assertEqual(target.read_bytes(),b'Changed working original')
        self.assertFalse((self.root/'results/solar-web-transport/manifest.json').exists())
        target.write_bytes(subprocess.check_output(['git','show',self.source+':'+first],cwd=self.root))
        encoded=self.root/(first+'.gz');encoded.write_bytes(b'User content')
        with self.assertRaisesRegex(FileExistsError,'transport|output|exists'):self.module.prepare(self.root,self.source)
        self.assertEqual(encoded.read_bytes(),b'User content')
        self.assertEqual(sum((self.root/(path+'.gz')).exists() for path in self.paths),1)

    def test_transport_never_follows_output_aliases_outside_case_folders(self):
        first=self.module.artifact_paths()[0]
        alias=self.root/(first+'.gz');escaped=self.root/'unrelated/new-transport.gz'
        alias.symlink_to(escaped)
        with self.assertRaisesRegex(ValueError,'symlink|alias'):self.module.prepare(self.root,self.source)
        self.assertTrue(alias.is_symlink());self.assertFalse(escaped.exists())
        self.assertFalse((self.root/'results/solar-web-transport/manifest.json').exists())

    def test_generator_must_be_frozen_before_transport_creation(self):
        (self.root/'scripts/prepare_solar_web_transport.py').write_text('# Different unfrozen generator\n')
        with self.assertRaisesRegex(RuntimeError,'generator|committed'):self.module.prepare(self.root,self.source)
        self.assertFalse((self.root/'results/solar-web-transport/manifest.json').exists())
