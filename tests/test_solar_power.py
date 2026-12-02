import unittest
from experiments.solar_power import charge_allowed, discharge
class PowerTests(unittest.TestCase):
 def test_fail_closed_for_each_guard(self):
  state=dict(profile_verified=True,config_verified=True,ntc_valid=True,cells_balanced=True,temperature_valid=True,protector_closed=True,pv_in_range=True,reset=False)
  self.assertTrue(charge_allowed(state))
  for key in state:
   bad=state|{key:not state[key]};self.assertFalse(charge_allowed(bad),key)
 def test_energy_and_no_free_hold_up(self):
  r=discharge(capacitance_f=20,load_w=6,duration_s=5,buffer_lifecycle=True)
  self.assertFalse(discharge(capacitance_f=12.6,load_w=6,duration_s=5)['completed'])
  self.assertTrue(r['completed']);self.assertAlmostEqual(r['initial_energy_j']-r['final_energy_j'],r['capacitor_work_j'],places=6)
  self.assertGreater(r['capacitor_work_j'],r['delivered_energy_j'])
  self.assertFalse(discharge(capacitance_f=0,load_w=6,duration_s=5)['completed'])
  self.assertFalse(discharge(capacitance_f=12.6,load_w=6,duration_s=5,buffer_lifecycle=False)['completed'])
 def test_higher_demand_never_gives_more_hold_up(self):
  a=discharge(load_w=6,duration_s=10);b=discharge(load_w=12,duration_s=10)
  self.assertLessEqual(b['hold_s'],a['hold_s'])
 def test_manager_unknown_and_imbalance_inhibit(self):
  self.assertFalse(discharge(manager_qualified=False)['completed'])
  self.assertFalse(discharge(cells_balanced=False)['completed'])
