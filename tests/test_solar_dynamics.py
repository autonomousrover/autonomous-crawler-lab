import unittest
import numpy as np
import mujoco
from experiments.solar_dynamics import model_xml, generate_cases, static_check
class DynamicsTests(unittest.TestCase):
 def payload(self):
  return dict(nominal_payload_kg=.5,conservative_payload_kg=.7,payload_com_chassis_m=[.01,0,.08],conservative_payload_com_chassis_m=[.02,0,.09],nominal_inertia_kg_m2=(np.eye(3)*.002).tolist(),conservative_inertia_kg_m2=(np.eye(3)*.003).tolist(),collision_boxes=[dict(id='roof',size_m=[.15,.12,.01],center_chassis_m=[0,0,.1]),dict(id='board',size_m=[.05,.02,.01],center_chassis_m=[0,0,.04])])
 def test_compiled_mass_cg_and_separated_collisions(self):
  p=self.payload();c=dict(panel='P126',profile='nominal',base_mass_kg=.6,slope_deg=20,friction=.6)
  m=mujoco.MjModel.from_xml_string(model_xml(c,p));d=mujoco.MjData(m);mujoco.mj_forward(m,d);check=static_check(m,d,c,p)
  self.assertAlmostEqual(check['compiled_mass_kg'],1.1);self.assertLess(check['cg_error_m'],1e-10);self.assertEqual(len([x for x in range(m.ngeom) if m.geom(x).name.startswith('solar_')]),2)
 def test_generated_matrix_has_controls_and_no_duplicate_names(self):
  p={'base_mass_kg':[.35,.6,.84],'grades_deg':[0,10,20,30],'friction':[.35,.6,.9],'obstacles_m':[.01,.02,.03,.04],'cross_slopes_deg':[-30,-20,-10,10,20,30]}
  cases=generate_cases(p);self.assertEqual(len(cases),332);self.assertEqual(len({c['name'] for c in cases}),len(cases));self.assertTrue(any(c['profile']=='unladen' for c in cases))
 def test_mass_control_changes_contacts_without_changing_mass_or_cg(self):
  p=self.payload();c=dict(panel='P126',profile='nominal',base_mass_kg=.6,slope_deg=0,friction=.6)
  m=mujoco.MjModel.from_xml_string(model_xml(c|{'collision_mode':'mass-only'},p));d=mujoco.MjData(m);mujoco.mj_forward(m,d)
  self.assertAlmostEqual(float(m.body_mass.sum()),1.1)
  self.assertLess(static_check(m,d,c,p)['cg_error_m'],1e-10)
  self.assertEqual(sum(m.geom_contype[m.geom('solar_'+str(i)).id]for i in range(2)),0)
 def test_static_gate_cannot_pass_sideways_slide(self):
  from experiments.solar_dynamics import classify
  self.assertFalse(classify(False,True,False,0,0,30,.25))
  self.assertTrue(classify(False,True,False,0,0,30,.01))
