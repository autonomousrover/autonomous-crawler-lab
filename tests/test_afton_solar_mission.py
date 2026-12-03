import unittest
from experiments import afton_solar_mission as m

class StorageTests(unittest.TestCase):
 def test_closed_energy_ledger(self):
  out=m.storage_step(3,1,2,4,60,5.55,.9,.92,1.26,True)
  self.assertAlmostEqual(3+2/60,out['battery_wh']+out['load_served_wh']+out['loss_wh']+out['spill_wh'],places=12)
 def test_no_charge_control_still_uses_direct_solar(self):
  out=m.storage_step(2,0,3,1,60,5.55,.9,.92,1.26,False)
  self.assertEqual(out['battery_wh'],2)
  self.assertAlmostEqual(out['spill_wh'],2/60)
 def test_exhaustion_cannot_supply_unavailable_energy(self):
  out=m.storage_step(0,0,0,10,60,5.55,.9,.92,1.26,True)
  self.assertEqual(out['load_served_wh'],0)
  self.assertAlmostEqual(out['unserved_wh'],1/6)
 def test_voltage_taper_surrogate_limits_high_soc_charge(self):
  high=m.storage_step(5.5,0,10,0,60,5.55,.9,.92,1.26,True)
  low=m.storage_step(2,0,10,0,60,5.55,.9,.92,1.26,True)
  self.assertLess(high['charge_bus_wh'],low['charge_bus_wh'])
 def test_hysteresis_requires_battery_and_cap(self):
  self.assertFalse(m.can_restart(4,.001,5.55, .7,.01))
  self.assertFalse(m.can_restart(2,.02,5.55, .7,.01))
  self.assertTrue(m.can_restart(4,.02,5.55, .7,.01))
 def test_reserve_useful_energy(self):
  self.assertAlmostEqual(m.cap_useful_wh(20),.025)
  self.assertAlmostEqual(m.cap_useful_wh(12.6),.01575)

if __name__=='__main__':unittest.main()

class MissionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  import json
  cls.config=json.loads((m.ROOT/'configs/afton72/mission.json').read_text())
  cls.route=m.load_route(m.ROOT)
  cls.config['duration_h']=1
  cls.sun=m.solar_table(cls.config,cls.route)
 def test_dark_low_soc_stops_and_retains_position(self):
  out=m.simulate(self.config,{'id':'test','initial_soc':.2},self.route,self.sun)
  self.assertEqual(out['summary']['distance_m'],0)
  self.assertEqual(out['summary']['restart_count'],0)
  self.assertLess(out['summary']['energy_residual_wh'],1e-8)
  self.assertTrue(any('low_energy_stop'==e['event'] for e in out['events']))
 def test_low_traction_cannot_force_trajectory(self):
  out=m.simulate(self.config,{'id':'test','drive':self.config['drive']|{'friction':0.}},self.route,self.sun)
  self.assertEqual(out['summary']['distance_m'],0)
  self.assertTrue(out['summary']['traction_failure'])
 def test_state_persists_without_daily_reset(self):
  out=m.simulate(self.config,{'id':'test'},self.route,self.sun)
  rows=out['trace'];self.assertTrue(all(b['distance_m']>=a['distance_m'] for a,b in zip(rows,rows[1:])))
  self.assertLess(out['summary']['energy_residual_wh'],1e-8)

class SafetyRegressionTests(unittest.TestCase):
 def test_dead_bus_does_not_hold_active_brake(self):
  import json
  cfg=json.loads((m.ROOT/'configs/afton72/mission.json').read_text());cfg['duration_h']=.03
  cfg['initial_position_m']=20;cfg['initial_soc']=0;cfg['parking']='active';cfg['panel_w']=0
  route=m.load_route(m.ROOT);sun=m.solar_table(cfg,route)
  out=m.simulate(cfg,{'id':'hold_dead'},route,sun)
  self.assertTrue(out['summary']['parking_failure'])
  self.assertLess(out['summary']['distance_m'],20)
 def test_cap_leaks_during_blackout(self):
  import json
  cfg=json.loads((m.ROOT/'configs/afton72/mission.json').read_text());cfg['duration_h']=1
  cfg['initial_soc']=0;cfg['panel_w']=0
  route=m.load_route(m.ROOT);sun=m.solar_table(cfg,route)
  out=m.simulate(cfg,{'id':'dark'},route,sun)
  short=m.simulate(cfg|{'duration_h':.1},{'id':'short'},route,sun)
  self.assertLess(out['summary']['final_cap_wh'],short['summary']['final_cap_wh']-.003)
 def test_component_ledger_closes(self):
  import json
  cfg=json.loads((m.ROOT/'configs/afton72/mission.json').read_text());cfg['duration_h']=1
  route=m.load_route(m.ROOT);sun=m.solar_table(cfg,route)
  out=m.simulate(cfg,{'id':'close'},route,sun)
  self.assertAlmostEqual(sum(out['summary']['components_wh'].values()),out['summary']['load_wh'],places=9)

class ReserveAdmissionTests(unittest.TestCase):
 def test_partial_energy_does_not_qualify_voltage_transient(self):
  self.assertFalse(m.reserve_ready(20,.012))
 def test_nominal_full_bank_qualifies_reference_transient(self):
  self.assertTrue(m.reserve_ready(20,m.cap_useful_wh(20)))
 def test_aged_bank_keeps_known_failure(self):
  self.assertFalse(m.reserve_ready(12.6,m.cap_useful_wh(12.6)))
