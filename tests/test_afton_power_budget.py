"""Independent arithmetic checks for the assumed bus-side power budget."""
import math
import unittest

try:
    from experiments.afton_power_budget import load_budget
except ImportError:
    load_budget = None


class PowerBudgetTests(unittest.TestCase):
    def test_awake_driving_rail_losses_and_single_bleed(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        result = load_budget('driving')
        expected = (.916 + .05) / .85 + (4 + .025) / .85 + .004 + .03 + .15
        self.assertAlmostEqual(result['total_w'], expected)
        self.assertAlmostEqual(result['components']['pi_bleed_bus_w'], .025 / .85)
        self.assertEqual(result['components']['motor_bus_w'], 0)
        self.assertAlmostEqual(sum(result['components'].values()), result['total_w'])

    def test_sleep_is_lower_and_compute_remains_off(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        sleep = load_budget('sleep')
        self.assertAlmostEqual(sleep['total_w'], (.03 + .01) / .85 + .005 / .85 + .004)
        self.assertEqual(sleep['components']['pi_bleed_bus_w'], 0)
        self.assertEqual(sleep['components']['esc_bec_bus_w'], 0)
        self.assertLess(sleep['total_w'], load_budget('parked_awake')['total_w'])

    def test_inclusive_compute_states_do_not_add_new_inference_or_radio(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        values = [load_budget(state)['total_w'] for state in
                  ('parked_awake', 'sensing', 'image_processing', 'wifi_transfer')]
        self.assertEqual(len(set(values)), 1)

    def test_boot_shutdown_and_external_off(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        self.assertAlmostEqual(load_budget('boot')['components']['compute_bus_w'], 6 / .85)
        self.assertAlmostEqual(load_budget('shutdown')['components']['compute_bus_w'], 3 / .85)
        off = load_budget('parked_awake', compute_phase='off', compute_mode='periodic')
        self.assertAlmostEqual(off['components']['compute_bus_w'], .005 / .85)
        self.assertEqual(off['components']['pi_bleed_bus_w'], 0)

    def test_holding_is_separate_from_motor_route_power(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        held = load_budget('holding')
        parked = load_budget('parked_awake')
        self.assertAlmostEqual(held['total_w'] - parked['total_w'], 2)
        self.assertEqual(held['components']['motor_bus_w'], 0)

    def test_coordinated_day_and_run_sensitivity(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        actual = load_budget('driving', params={'controller_mode': 'coordinated', 'pi_run_w': 2})
        self.assertAlmostEqual(actual['components']['controller_bus_w'], .316 / .85)
        self.assertAlmostEqual(actual['components']['compute_bus_w'], 2 / .85)

    def test_invalid_inputs_are_rejected(self):
        self.assertIsNotNone(load_budget, 'power budget implementation required')
        for kwargs in [dict(state='undefined'), dict(state='sleep', compute_phase='bad'),
                       dict(state='driving', params={'aon_efficiency': 0}),
                       dict(state='driving', params={'holding_w': -1}),
                       dict(state='driving', params={'pi_run_w': math.nan})]:
            with self.assertRaises(ValueError):
                load_budget(**kwargs)


if __name__ == '__main__':
    unittest.main()
