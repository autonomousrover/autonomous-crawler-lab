import math
from experiments.mechanics import required_force, traction_margin, simulate_case

def test_flat_rolling_force_scales_with_mass():
    assert math.isclose(required_force(1, 0, .03), .03*9.81)
    assert math.isclose(required_force(2, 0, .03), 2*required_force(1,0,.03))

def test_traction_limit_matches_ideal_incline():
    assert abs(traction_margin(1,30,math.tan(math.radians(30)),0))<1e-10
    assert traction_margin(1,30,.3,.03)<0

def test_unpowered_flat_rover_stays_near_start():
    result,_=simulate_case({'slope_deg':0,'friction':.8,'drive':False}, duration=1.0)
    assert abs(result['distance_m'])<.015
    assert result['finite']

def test_powered_flat_rover_moves_forward():
    result,_=simulate_case({'slope_deg':0,'friction':.8,'drive':True}, duration=2.0)
    assert result['distance_m']>.1
    assert not result['overturned']

def test_uphill_case_starts_from_rest_at_contact_not_downhill_runup():
    result,rows=simulate_case({'slope_deg':30,'friction':.9}, duration=.1)
    assert abs(rows[0][1])<.001
    assert abs(rows[0][5])<20
