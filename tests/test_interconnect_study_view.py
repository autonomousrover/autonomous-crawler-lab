import hashlib
import io
import json
import unittest
import zipfile
from pathlib import Path

from scripts.build_interconnect_view import derive, blob


class StudyView(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.archive = derive()

    def test_recorded_inventory(self):
        assets = self.data['assets']
        for key, row in assets.items():
            raw = Path(row['source']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['sha256'], key)
        for variant, count in [('harness', 520), ('carrier', 509)]:
            src = assets[f'board/{variant}/complete-bom.json']['source']
            self.assertEqual(len(json.loads(Path(src).read_bytes())), count)
            self.assertEqual(len([k for k in assets if k.startswith(f'schematic/{variant}/svg/')]), 20)
        self.assertAlmostEqual(self.data['results']['aged_seconds'],4.795)
        self.assertAlmostEqual(self.data['results']['fresh_seconds'],8.005)
        self.assertAlmostEqual(self.data['results']['stop_wh'][0],.244,places=3)
        self.assertAlmostEqual(self.data['results']['stop_wh'][1],.428,places=3)
        cases = json.loads(Path(assets['fixture/cases.json']['source']).read_bytes())
        for case in cases['analog']:
            for leaf in ('case.cir','trace.dat','stdout.txt'):
                self.assertIn(f'fixture/analog/{case}/{leaf}',assets)
        for case in cases['lifecycle']:
            self.assertIn(f'fixture/lifecycle/{case}.csv.gz',assets)

    def test_source_bundle(self):
        with zipfile.ZipFile(io.BytesIO(self.archive)) as z:
            self.assertIn('Rover.kicad_sym',z.namelist())
            self.assertIn('Rover.pretty/Carrier_Wire_Lands_044.kicad_mod',z.namelist())
            self.assertEqual(len([n for n in z.namelist() if n.endswith('.kicad_sch')]),40)
            for name in z.namelist():
                self.assertEqual(z.read(name),blob('1bad75fd1d3c325ec945092d500d7b6dd06c1e3c','pcb/interconnect/'+name))
            self.assertFalse(any(n.endswith('.kicad_pcb') for n in z.namelist()))
