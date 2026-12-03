import unittest
from experiments import pi_battery_mission as m

class BatteryMissionTests(unittest.TestCase):
 def test_replacement_mass_subtracts_existing_allocation(self):
  self.assertAlmostEqual(m.replacement_mass(1.396260689,60,70,10),1.416260689)
  self.assertAlmostEqual(m.replacement_mass(1.396260689,60,60,0),1.396260689)
 def test_input_mass_rejects_negative_complete_pack(self):
  with self.assertRaises(ValueError):m.replacement_mass(1,60,-1,0)
 def test_ledger_closes_and_initial_solar_origins_persist(self):
  out=m.storage_with_origins(3,3,2,4,60,5,.9,.92,1.26,True)
  self.assertAlmostEqual(3+2/60,out['battery_wh']+out['load_served_wh']+out['loss_wh']+out['spill_wh'],places=11)
  self.assertAlmostEqual(out['initial_remaining_wh'],3-out['initial_draw_wh'])
  out2=m.storage_with_origins(out['battery_wh'],out['initial_remaining_wh'],4,0,60,5,.9,.92,1.26,True)
  self.assertEqual(out2['initial_remaining_wh'],out['initial_remaining_wh'])
 def test_no_charge_cannot_fabricate_solar_stored_energy(self):
  out=m.storage_with_origins(0,0,10,0,60,5,.9,.92,1.26,False)
  self.assertEqual(out['battery_wh'],0)
  self.assertEqual(out['initial_remaining_wh'],0)
 def test_synthetic_course_keeps_chainage_and_adds_rise(self):
  route=[{'s_m':0,'z_m':100},{'s_m':10,'z_m':102}]
  self.assertAlmostEqual(m.height_at(25,route,True),105)
  self.assertAlmostEqual(m.height_at(25,route,False),102)
 def test_energy_reserve_is_absolute_not_soc_scaled(self):
  c={'controller_sleep_rail_w':.03,'carrier_sleep_rail_w':.01,'pi_off_rail_w':.005,'aon_efficiency':.85,'compute_efficiency':.85,'cap_leak_w':.004,'cap_charge_efficiency':.85,'eta_discharge':.92,'control_reserve_h':48,'poll_duration_s':10,'poll_interval_s':1800,'controller_poll_rail_w':.916,'carrier_active_rail_w':.05}
  self.assertGreater(m.control_reserve_wh(c),3)
  self.assertLess(m.control_reserve_wh(c),4)
 def test_task_accounting_conserves_request_count(self):
  result=m.service_accounting([{'status':'completed','on_time':True},{'status':'completed','on_time':False},{'status':'expired'},{'status':'pending'},{'status':'failed'}])
  self.assertEqual(result['tasks_requested'],sum(result[k] for k in ['tasks_completed','tasks_missed','tasks_pending','tasks_failed']))
  self.assertEqual(result['tasks_on_time'],1)

class IntegrationTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  import json
  from pathlib import Path
  cls.c=json.loads((m.ROOT/'configs/pi-wake-battery/protocol.json').read_text());cls.c['duration_h']=2
  cls.p=json.loads((m.ROOT/'configs/pi-wake-battery/packs.json').read_text())['candidates'][0]
  cls.route=m.load_route(m.ROOT)
  cls.sun=m.solar_table(cls.c,cls.route)
  cls.drive=json.loads((m.ROOT/'configs/afton72/mission.json').read_text())['drive']
 def run_case(self,**extra):
  case=dict(id='test',pack_id=self.p['id'],course='synthetic',policy='bounded',environment='clear',initial_mode='equal_wh');case.update(extra)
  return m.simulate(self.c,case,self.p,self.route,self.sun,self.drive)
 def test_dark_energy_persists_with_no_teleport_or_free_wait(self):
  out=self.run_case();self.assertEqual(out['summary']['distance_m'],0)
  self.assertLess(out['summary']['final_battery_wh'],out['summary']['initial_wh'])
  self.assertGreater(out['summary']['poll_hours'],0)
  self.assertLess(out['summary']['energy_residual_wh'],1e-8)
 def test_daylight_work_and_counted_phases(self):
  original=self.c['start'];self.c['start']='2022-09-07T09:00:00-05:00'
  sun=self.sun
  try:
   self.sun=m.solar_table(self.c,self.route);out=self.run_case()
   self.assertGreater(out['summary']['tasks_completed'],0)
   self.assertGreater(out['summary']['phase_hours']['boot'],0)
   self.assertGreater(out['summary']['distance_m'],0)
   self.assertTrue(out['summary']['shutdown_integrity'])
   self.assertLess(out['summary']['energy_residual_wh'],1e-8)
  finally:self.c['start']=original;self.sun=sun

class ArtifactPathTests(unittest.TestCase):
 def test_manifest_accepts_relative_output_path(self):
  import tempfile
  from pathlib import Path
  with tempfile.TemporaryDirectory(dir=m.ROOT/'results') as d:
   p=Path(d);(p/'value.json').write_text('{}')
   m.manifest(p.relative_to(m.ROOT),['configs/pi-wake-battery/protocol.json'],'test')
   self.assertTrue((p/'manifest.json').exists())

class AdmissionOverrideTests(IntegrationTests):
 def test_longer_higher_power_work_cannot_borrow_control_reserve(self):
  import copy
  sun=copy.deepcopy(self.sun);sun['zenith'][:]=0;sun['poa'][:]=0
  case=dict(id='long_task',pack_id=self.p['id'],course='afton',policy='bounded',environment='clear',initial_mode='equal_wh',overrides={'work_s':600,'pi_run_rail_w':6})
  out=m.simulate(self.c,case,self.p,self.route,sun,self.drive)
  self.assertEqual(out['summary']['phase_hours']['boot'],0)
  self.assertEqual(out['summary']['tasks_completed'],0)
  self.assertGreater(out['summary']['tasks_deferred'],0)
 def test_poll_period_is_independent_of_task_cadence(self):
  case=dict(id='poll',pack_id=self.p['id'],course='afton',policy='bounded',environment='clear',initial_mode='equal_wh',overrides={'poll_interval_s':60})
  out=m.simulate(self.c,case,self.p,self.route,self.sun,self.drive)
  self.assertAlmostEqual(out['summary']['poll_hours'],self.c['duration_h']*10/60)
