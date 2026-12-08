from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest
from experiments import mechanical_r2_study as st
if importlib.util.find_spec('experiments.mechanical_r2_docking'):
    from experiments import mechanical_r2_docking as dk
else:dk=None
ROOT=Path(__file__).resolve().parents[1]

class Dock(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(dk,'Underside contact design is absent')
        self.d=st.frame_design(ROOT)

    def test_solder_rows_become_stationary_terminals(self):
        d=self.d
        expected={(e['segment_id'],e['end'])for k,u in d['local']['stations'].items()
                  if k.startswith('PCB')for e in u['endpoints'] if 'drill_mm' in e}
        self.assertEqual(len(expected),199)
        for seg,end in expected:
            row=d['dock_endpoints'][seg][end]
            self.assertIn(row['id'],d['instances'])
            self.assertGreater(row['insertion_mm'],1)
            self.assertGreaterEqual(row['insulated_mm'],0)
            self.assertIn(row['xyz'][2],[71,130])

    def test_plates_have_positive_attachment_and_both_contact_sides(self):
        d=self.d
        self.assertEqual(sum(k.startswith('dock/PCB') for k in d['docking']['plates']),11)
        for row in d['docking']['contacts']:
            for key in ('pin','socket','plate','board'):
                self.assertIn(row[key],d['instances'])
            self.assertGreater(row['mated_mm'],2.33)
            self.assertLess(row['mated_mm'],3.81)
            self.assertGreater(row['pitch_clearance_mm'],0)
            self.assertNotEqual(d['instances'][row['pin']]['group'],d['instances'][row['socket']]['group'])

    def test_provisional_pin_does_not_silently_qualify(self):
        spec=dict(dk.DEFAULT_PIN,source_status='provisional')
        self.assertFalse(dk.spec_check(spec)['pass'])


    def test_native_depth_uses_geometry_and_rejects_eccentricity(self):
        # Artificial measured bounds; caller derives them from native solids.
        r=dict(pin='male',socket='female',board='board',plate='strip',mated_mm=3.05)
        b={'male':[[-1,-1,0],[1,1,8]],'female':[[-1,-1,-4],[1,1,3.05]],
           'board':[[-3,-3,7],[3,3,8.6]],'strip':[[-3,-3,1],[3,3,2.6]]}
        self.assertTrue(dk.engagement(r,b)['pass'])
        b['female']=[[-.9,-1,-4],[1.1,1,3.05]]
        self.assertFalse(dk.engagement(r,b)['pass'])

    def test_pcb8_relief_changes_only_the_tray_corner_descriptor(self):
        # This successor fixture must leave the frozen design and original screw intact.
        baseline = self.d
        candidate = deepcopy(baseline)
        tray_key = "PCB8/PCB8-tray"
        screw_key = "dock/PCB8-post0-screw"
        tray = candidate["instances"][tray_key]
        mount, = [row for row in baseline["mounts"] if row["screw"] == screw_key]
        self.assertEqual(mount["axis_mm"], [31, 190.75])
        screw = baseline["instances"][screw_key]
        head, = screw["union"]
        self.assertEqual(head["size"], [5.5, 5.5, 3])
        self.assertAlmostEqual(screw["xyz"][2] + head["xyz"][2], mount["seat_z_mm"])

        dk.apply_pcb8_head_relief(candidate)

        old_cuts = baseline["instances"][tray_key]["cuts"]
        self.assertEqual(tray["cuts"][:-1], old_cuts)
        tool = tray["cuts"][-1]
        self.assertEqual(tool["kind"], "cylinder")
        self.assertAlmostEqual(tool["size"][0], 6)
        self.assertAlmostEqual(tool["size"][1], 6)
        x, y, z = st.plus(tray["xyz"], tool["xyz"])
        self.assertAlmostEqual(x + tool["size"][0] / 2, 31)
        self.assertAlmostEqual(y + tool["size"][1] / 2, 190.75)
        self.assertAlmostEqual(z, 137.8)
        self.assertAlmostEqual(z + tool["size"][2], 143.9)

        # Existing cuts, unions, fasteners, seats, bearings and all other
        # descriptor records must survive. This does not measure native ligaments.
        without_relief = deepcopy(candidate)
        without_relief["instances"][tray_key]["cuts"].pop()
        self.assertEqual(without_relief, baseline)

    def test_pcb8_corner_relief_remains_world_aligned_in_tray_relative_coordinates(self):
        tray_key = "PCB8/PCB8-tray"
        shifted = deepcopy(self.d)
        tray = shifted["instances"][tray_key]
        # Move only the fixture's descriptor datum to expose a mistaken local cut.
        # This is a coordinate fixture and is never used for native clearance.
        tray["xyz"] = st.plus(tray["xyz"], [2, -3, 1])

        dk.apply_pcb8_head_relief(shifted)

        tool = tray["cuts"][-1]
        self.assertEqual(tool["kind"], "cylinder")
        x, y, z = st.plus(tray["xyz"], tool["xyz"])
        self.assertAlmostEqual(x + tool["size"][0] / 2, 31)
        self.assertAlmostEqual(y + tool["size"][1] / 2, 190.75)
        self.assertAlmostEqual(z, 137.8)
        self.assertAlmostEqual(z + tool["size"][2], 143.9)

    def test_driver_and_moving_wire_assignment(self):
        from experiments import mechanical_r2_system_cad as nc
        rec={'t':{'group':'PCB8'},'wire':{'group':'loom','travels_with':'PCB8'},'fixed':{'group':'loom'}}
        self.assertEqual(nc.carried(rec,set(rec),['PCB8']),['t','wire'])

    def test_independent_field_service_population(self):
        from experiments import mechanical_r2_system_cad as nc
        self.assertEqual(len(nc.FIELD_TRAYS),14)
        self.assertEqual(set(nc.FIELD_TRAYS),{'battery','ESC','GNSS',*('PCB'+str(n) for n in range(1,12))})
