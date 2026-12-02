"""Synthetic limiting cases; no preregistered mission cases execute here."""
import importlib
import math
import unittest

try:
    model = importlib.import_module('experiments.solar_energy')
except ModuleNotFoundError:
    model = None


class SolarEnergyTests(unittest.TestCase):
    def step(self, **changes):
        self.assertIsNotNone(model, 'Solar energy implementation is missing')
        args = dict(initial_wh=1., solar_raw_wh=0., load_wh=0., duration_h=1.,
                    capacity_wh=2., reserve_wh=0., pv_efficiency=1.,
                    load_efficiency=1., charge_efficiency=1., discharge_efficiency=1.,
                    charge_limit_w=10., charging_enabled=True)
        args.update(changes)
        return model.energy_step(**args)

    def test_zero_flow_preserves_storage(self):
        r = self.step()
        self.assertEqual(r['final_wh'], 1.)
        self.assertEqual(r['loss_wh'], 0.)

    def test_dark_load_exhausts_finite_energy(self):
        r = self.step(load_wh=3.)
        self.assertEqual(r['final_wh'], 0.)
        self.assertEqual(r['served_wh'], 1.)
        self.assertEqual(r['unserved_wh'], 2.)

    def test_charge_current_cap_and_capacity_curtail_excess(self):
        r = self.step(initial_wh=1.9, solar_raw_wh=3., charge_limit_w=.5,
                      charge_efficiency=.8)
        self.assertAlmostEqual(r['final_wh'], 2.)
        self.assertAlmostEqual(r['charge_bus_wh'], .125)
        self.assertAlmostEqual(r['curtailed_wh'], 2.875)

    def test_unknown_oem_charge_limits_inhibit_storage(self):
        r = self.step(solar_raw_wh=3., charging_enabled=False)
        self.assertEqual(r['final_wh'], 1.)
        self.assertEqual(r['curtailed_wh'], 3.)

    def test_direct_solar_load_does_not_cycle_battery(self):
        r = self.step(solar_raw_wh=1., load_wh=1.)
        self.assertEqual(r['final_wh'], 1.)
        self.assertEqual(r['discharged_wh'], 0.)
        self.assertEqual(r['charge_bus_wh'], 0.)

    def test_losses_and_reserve_conserve_raw_source_energy(self):
        r = self.step(initial_wh=.9, solar_raw_wh=.7, load_wh=1., reserve_wh=.2,
                      pv_efficiency=.83, load_efficiency=.87,
                      charge_efficiency=.91, discharge_efficiency=.93)
        self.assertGreaterEqual(r['final_wh'], .2)
        self.assertAlmostEqual(.9+.7, r['final_wh']+r['served_wh']+
                               r['curtailed_wh']+r['loss_wh'], places=12)

    def test_negative_energy_is_rejected(self):
        with self.assertRaises(ValueError):
            self.step(load_wh=-1.)

    def test_periodic_overlap_resolves_short_motion_burst(self):
        self.assertIsNotNone(model, 'Solar energy implementation is missing')
        self.assertAlmostEqual(model.periodic_overlap(0., 30., 600., 0., 12.), 12.)
        self.assertAlmostEqual(model.periodic_overlap(590., 620., 600., 0., 12.), 12.)
        self.assertAlmostEqual(model.periodic_overlap(0., 1200., 600., 0., 12.), 24.)

    def test_moving_load_sensitivity_changes_actual_requested_energy(self):
        self.assertIsNotNone(model, 'Solar energy implementation is missing')
        p = model.synthetic_protocol()
        a = model.simulate_case(p, p['cases'][0])
        c = dict(p['cases'][0], drive_motion_w_override=20.)
        b = model.simulate_case(p, c)
        self.assertGreater(b['summary']['requested_load_wh'],
                           a['summary']['requested_load_wh'])

    def test_cap_recharge_is_paid_by_battery_with_no_solar(self):
        self.assertIsNotNone(model, 'Solar energy implementation is missing')
        p = model.synthetic_protocol()
        p['panel_expected_stc_w']['fixture'] = 0
        with_cap = model.simulate_case(p, p['cases'][0])['summary']
        p['reserve']['capacity_wh'] = 0
        no_cap = model.simulate_case(p, p['cases'][0])['summary']
        self.assertGreater(no_cap['final_battery_wh'], with_cap['final_battery_wh'])
        self.assertAlmostEqual(no_cap['final_battery_wh']-with_cap['final_battery_wh'],
            with_cap['final_cap_wh']+with_cap['loss_wh']-no_cap['loss_wh'], places=10)

    def test_synthetic_two_store_trace_conserves_energy(self):
        self.assertIsNotNone(model, 'Solar energy implementation is missing')
        p = model.synthetic_protocol()
        r = model.simulate_case(p, p['cases'][0])
        self.assertLess(abs(r['summary']['ledger_residual_wh']), 1e-9)
        self.assertTrue(all(0 <= x['battery_wh'] <= p['battery']['capacity_wh'] for x in r['trace']))
        self.assertTrue(all(0 <= x['cap_wh'] <= p['reserve']['capacity_wh'] for x in r['trace']))
        self.assertGreater(r['summary']['cap_charged_wh'], 0.)


if __name__ == '__main__':
    unittest.main()
