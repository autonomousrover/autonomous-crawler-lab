"""Prospective042 regression: waiting service has priority over discretionary drive."""
import copy,json,unittest
import numpy as np
from experiments import pi_battery_mission as m

class ServicePriorityTests(unittest.TestCase):
 def test_pending_service_increases_tasks_without_extra_harvest_or_initial_energy(self):
  c=json.loads((m.ROOT/'configs/pi-wake-battery/protocol.json').read_text());c.update(duration_h=4,start='2022-09-07T09:00:00-05:00')
  pack=json.loads((m.ROOT/'configs/pi-wake-battery/packs.json').read_text())['candidates'][0]
  route=m.load_route(m.ROOT);sun=m.solar_table(c,route);sun['zenith']=np.full_like(sun['zenith'],30);sun['poa'][:]=1000/(c['panel_w']*c['pv_to_bus']*c['temperature_factor']);sun['poa']=np.asfortranarray(sun['poa'])
  drive=json.loads((m.ROOT/'configs/afton72/mission.json').read_text())['drive']
  case=dict(id='fixture',pack_id=pack['id'],policy='bounded',course='synthetic',initial_mode='equal_wh',environment='clear')
  old=m.simulate(c,case,pack,route,sun,drive)
  new=m.simulate(c,case|{'policy':'service_first','overrides':{'defer_motor_for_pending_task':True}},pack,route,sun,drive)
  self.assertEqual(new['summary']['initial_wh'],old['summary']['initial_wh'])
  self.assertEqual(new['summary']['tasks_requested'],old['summary']['tasks_requested'])
  self.assertAlmostEqual(new['summary']['solar_wh'],old['summary']['solar_wh'],places=8)
  self.assertGreater(new['summary']['tasks_completed'],old['summary']['tasks_completed'])
  self.assertGreater(new['summary']['tasks_on_time'],old['summary']['tasks_on_time'])
  self.assertLess(new['summary']['distance_m'],old['summary']['distance_m'])
  self.assertLess(new['summary']['energy_residual_wh'],1e-8)
