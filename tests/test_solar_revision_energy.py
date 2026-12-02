"""Synthetic limiting cases for the revised antenna load; no mission cases run."""
import copy
import hashlib
import importlib
import unittest
from pathlib import Path

from experiments import solar_energy as original
try:
    revision = importlib.import_module('experiments.solar_revision_energy')
except ModuleNotFoundError:
    revision = None


class RevisionEnergyTests(unittest.TestCase):
    def simulate(self, protocol, case):
        self.assertIsNotNone(revision, 'Revised load wrapper is missing')
        return revision.simulate_case(protocol, case)

    def fixture(self):
        p = original.synthetic_protocol()
        p['antenna_load_revision'] = {'nominal_increment_w': .066}
        for k in ('day_controller_w', 'awake_day_controller_w', 'awake_night_controller_w'):
            p['loads'][k] += .066
        return p

    def test_zero_increment_reproduces_original_trace_exactly(self):
        p = original.synthetic_protocol()
        expected = original.simulate_case(p, p['cases'][0])
        c = dict(p['cases'][0], antenna_increment_w=0.)
        got = self.simulate(self.fixture(), c)
        self.assertEqual(got['trace'], expected['trace'])

    def test_nominal_increment_has_exact_day_energy_cost(self):
        p = self.fixture(); before = copy.deepcopy(p)
        c = dict(p['cases'][0], antenna_increment_w=.066)
        r = self.simulate(p, c)
        base = original.simulate_case(original.synthetic_protocol(), p['cases'][0])
        self.assertAlmostEqual(r['summary']['requested_load_wh']-
                               base['summary']['requested_load_wh'], .066*120/3600, places=12)
        self.assertEqual(p, before)

    def test_coordinated_night_sleep_keeps_gnss_off(self):
        p = self.fixture(); p['daylight_h'] = [6,18]
        a = self.simulate(p, dict(p['cases'][0], antenna_increment_w=0.))
        b = self.simulate(p, dict(p['cases'][0], antenna_increment_w=.10))
        self.assertEqual(a['trace'], b['trace'])

    def test_awake_night_pays_gnss_increment(self):
        p = self.fixture(); p['daylight_h'] = [6,18]
        a = self.simulate(p, dict(p['cases'][0], controller='awake', antenna_increment_w=0.))
        b = self.simulate(p, dict(p['cases'][0], controller='awake', antenna_increment_w=.10))
        self.assertAlmostEqual(b['summary']['requested_load_wh']-
                               a['summary']['requested_load_wh'], .10*120/3600, places=12)

    def test_extreme_increment_conserves_finite_dark_stores(self):
        p = self.fixture(); p['daylight_h'] = [6,18]
        p['battery']['initial_soc'] = .201
        c = dict(p['cases'][0], controller='awake', antenna_increment_w=.10,
                 charging_enabled=False)
        r = self.simulate(p, c)
        self.assertGreater(r['summary']['unserved_wh'], 0)
        self.assertLess(abs(r['summary']['ledger_residual_wh']), 1e-9)
        self.assertTrue(all(0 <= x['battery_wh'] <= 5.55 for x in r['trace']))
        self.assertTrue(all(0 <= x['cap_wh'] <= p['reserve']['capacity_wh'] for x in r['trace']))

    def test_invalid_increment_rejected(self):
        p = self.fixture()
        for v in (-.01, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                self.simulate(p, dict(p['cases'][0], antenna_increment_w=v))

    def test_original_model_bytes_unchanged(self):
        path = Path(original.__file__)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         'f67cd70360736baf3147c28878e357533b3a97fde9b7a04e8b9bb43375916f39')


if __name__ == '__main__':
    unittest.main()
