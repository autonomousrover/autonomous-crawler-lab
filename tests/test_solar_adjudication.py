import unittest
from experiments.solar_adjudication import cross_drift, wheel_clearance
class AdjudicationTests(unittest.TestCase):
 def test_cross_drift_rejects_sideways_slide_even_without_forward_travel(self):
  self.assertAlmostEqual(cross_drift([0,0,0],[0,.25,0],0,0),.25)
  self.assertAlmostEqual(cross_drift([0,0,0],[0,0,.25],0,0),0)
 def test_rear_wheel_trailing_bound_matters(self):
  q=[1,0,0,0];s=[0]*4
  self.assertFalse(wheel_clearance([.47,0,.1],q,s,0,0))
  self.assertTrue(wheel_clearance([.51,0,.1],q,s,0,0))
