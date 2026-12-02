import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class InventoryTests(unittest.TestCase):
 def test_complete_unique_and_explicit_mass_boundary(self):
  import csv
  data=json.loads((ROOT/'configs/solar/inventory.json').read_text()); rows=data['components']; ids=[r['id'] for r in rows]
  self.assertEqual(len(ids),len(set(ids)))
  with (ROOT/'configs/integrated-electronics/bom.csv').open() as f:
   self.assertTrue({r['reference'] for r in csv.DictReader(f)}<=set(ids))
  for r in rows:
   self.assertLessEqual(r['mass_low_g'],r['mass_nominal_g']); self.assertLessEqual(r['mass_nominal_g'],r['mass_high_g']); self.assertGreaterEqual(r['mass_low_g'],0)
   self.assertTrue(r['mass_basis']); self.assertIn(r['scope'],['payload','base','excluded'])
  self.assertEqual(next(r for r in rows if r['id']=='battery')['scope'],'payload')
  self.assertEqual(next(r for r in rows if r['id']=='REG2')['scope'],'excluded')
  self.assertEqual(next(r for r in rows if r['id']=='BB1')['scope'],'excluded')
  self.assertEqual(sum(r['mass_nominal_g'] for r in rows if r['scope']=='base'),600)
