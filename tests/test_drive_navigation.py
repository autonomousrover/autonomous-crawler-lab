import math
import numpy as np
from experiments.drive_navigation import motor_case, navigate, watchdog_latency

def test_zero_command_cannot_create_motion_on_flat():
    result,trace=motor_case('off',grade_deg=0,target_m_s=0)
    assert abs(result['final_speed_m_s'])<1e-6
    assert result['electrical_energy_j']<1e-6

def test_closed_loop_tracks_reachable_flat_speed():
    result,trace=motor_case('flat',grade_deg=0,target_m_s=.2)
    assert abs(result['final_speed_m_s']-.2)<.02
    assert result['electrical_energy_j']>=0

def test_clean_pose_follows_centerline():
    result,trace=navigate(noise_m=0,dropout=False)
    assert result['rms_cross_track_m']<.025

def test_deterministic_seed_replays_navigation():
    a,_=navigate(noise_m=.5,seed=7)
    b,_=navigate(noise_m=.5,seed=7)
    assert a==b

def test_watchdog_includes_processing_period():
    assert math.isclose(watchdog_latency(.3,.02),.32)
