"""Conservation and limiting cases for the uncalibrated route/drive model."""
import importlib
import json
import math
from pathlib import Path
import tempfile
import unittest


class DriveTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('experiments.afton_energy_drive'),
                             'route/drive model has not been implemented')
        self.model = importlib.import_module('experiments.afton_energy_drive')

    def test_exact_vertical_work_independent_of_route_segmentation(self):
        sparse = [{'s_m': 0, 'z_m': 10}, {'s_m': 100, 'z_m': 40}]
        dense = [{'s_m': x, 'z_m': 10 + .3*x} for x in range(101)]
        expected = 2 * 9.81 * 30
        for route in [sparse, dense]:
            result = self.model.energy_bound(route, 2, 0, 1)
            self.assertAlmostEqual(result['vertical_work_j'], expected)
            self.assertAlmostEqual(result['electrical_work_wh'], expected/3600)

    def test_rolling_work_uses_horizontal_chainage(self):
        route = [{'s_m': 0, 'z_m': 0}, {'s_m': 100, 'z_m': 30}]
        result = self.model.energy_bound(route, 2, .1, .5)
        self.assertAlmostEqual(result['rolling_work_j'], 2*9.81*.1*100)
        self.assertAlmostEqual(result['electrical_work_wh'],
                               (2*9.81*30+2*9.81*.1*100)/.5/3600)

    def test_flat_free_rolling_retains_electrical_background(self):
        result = self.model.drive_point(0, .15, 1.4, {'rolling_resistance': 0})
        self.assertEqual(result['status'], 'driving')
        self.assertAlmostEqual(result['electrical_w'], .6)
        self.assertEqual(result['mechanical_w'], 0)
        self.assertAlmostEqual(result['speed_m_s'], .15)

    def test_torque_limited_stall_draws_power_without_progress(self):
        result = self.model.drive_point(math.radians(30), .15, 2,
                                        {'wheel_stall_torque_nm': .001})
        self.assertEqual(result['status'], 'stall')
        self.assertEqual(result['speed_m_s'], 0)
        self.assertEqual(result['mechanical_w'], 0)
        self.assertEqual(result['electrical_w'], 12)
        self.assertLess(result['torque_margin'], 0)

    def test_insufficient_traction_fails_progress(self):
        result = self.model.drive_point(math.radians(20), .15, 1.4,
                                        {'friction': .05})
        self.assertEqual(result['status'], 'slip')
        self.assertEqual(result['speed_m_s'], 0)
        self.assertGreater(result['electrical_w'], 0)

    def test_loaded_motor_reduces_speed_consistently(self):
        theta = math.atan(.2)
        result = self.model.drive_point(theta, .3, 1.4, {})
        self.assertEqual(result['status'], 'driving')
        self.assertLess(result['speed_m_s'], .3)
        self.assertGreater(result['speed_m_s'], 0)
        self.assertAlmostEqual(result['mechanical_w'],
                               result['required_force_n']*result['speed_m_s']/math.cos(theta))
        self.assertGreater(result['electrical_w'], result['mechanical_w'])
        self.assertGreater(result['efficiency'], 0)

    def test_zero_command_has_no_progress_and_finite_idle_draw(self):
        result = self.model.drive_point(math.atan(.1), 0, 1.4, {})
        self.assertEqual(result['speed_m_s'], 0)
        self.assertTrue(math.isfinite(result['electrical_w']))
        self.assertGreater(result['electrical_w'], 0)
        self.assertEqual(result['status'], 'stopped')

    def test_route_exposes_raw_and_smoothed_grade_and_enu_normal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            terrain = root/'results/afton/terrain'
            terrain.mkdir(parents=True)
            rows = [{'station_m': 0, 'elevation_m': 10, 'grade_5m_pct': 10},
                    {'station_m': 1, 'elevation_m': 10.2, 'grade_5m_pct': 11},
                    {'station_m': 2, 'elevation_m': 10.5, 'grade_5m_pct': 12}]
            (terrain/'terrain_pipeline.json').write_text(json.dumps({'route': rows}))
            normal = [0, .6, .8]
            mission = {'rows': [{'distance_m': 0,
                                 'rotation_columns': [1,0,0, 0,.8,-.6, *normal]}]}
            (terrain.parent/'mission.json').write_text(json.dumps(mission))
            result = self.model.load_route(root)
            self.assertEqual(len(result), 3)
            self.assertAlmostEqual(result[0]['slope_rad'], math.atan(.1))
            self.assertAlmostEqual(result[0]['slope_raw_rad'], math.atan(.2))
            self.assertEqual(result[0]['normal_enu'], normal)
            self.assertEqual(result[-1]['s_m'], 2)

    def test_invalid_physical_parameters_fail_explicitly(self):
        with self.assertRaises(ValueError):
            self.model.drive_point(0, .1, -1, {})
        with self.assertRaises(ValueError):
            self.model.energy_bound([{'s_m': 0,'z_m': 0}, {'s_m': 1,'z_m': 1}],1,.1,0)


if __name__ == '__main__':
    unittest.main()
