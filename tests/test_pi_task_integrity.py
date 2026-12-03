"""Post-run regression: a forced fixed-SOC stop cannot invent task checkpoints."""
import copy,json,unittest
from experiments import pi_battery_mission as m
class InterruptedTaskTests(unittest.TestCase):
 def test_fixed_soc_shutdown_fails_inflight_work_instead_of_resuming(self):
  import numpy as np
  c=json.loads((m.ROOT/'configs/pi-wake-battery/protocol.json').read_text());c.update(duration_h=1,start='2022-09-07T09:00:00-05:00',work_s=1800)
  pack=json.loads((m.ROOT/'configs/pi-wake-battery/packs.json').read_text())['candidates'][0];route=m.load_route(m.ROOT);sun=m.solar_table(c,route);sun['zenith']=np.full_like(sun['zenith'],30);sun['poa'][:]=0
  drive=json.loads((m.ROOT/'configs/afton72/mission.json').read_text())['drive'];case=dict(id='integrity_fixture',pack_id=pack['id'],policy='fixed_soc',course='afton',initial_mode='equal_wh',environment='clear')
  result=m.simulate(c,case,pack,route,sun,drive)
  self.assertEqual(result['tasks'][0]['status'],'failed')
  self.assertFalse(any(t['status']=='running' for t in result['tasks']))
  self.assertEqual(result['summary']['tasks_completed'],0)
  self.assertTrue(any(e['event']=='inflight_task_failed_on_shutdown' for e in result['events']))
