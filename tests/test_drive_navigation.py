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

def test_gearbox_passive_in_motoring_and_backdrive():
    from experiments.drive_navigation import gearbox_load
    for force in (-3.,3.):
        for omega in (-100.,100.):
            load=gearbox_load(force,omega)
            output_power=force*.03/90*omega
            assert load*omega-output_power>=-1e-10

def test_wheel_odometry_stops_when_wheels_stop():
    from experiments.drive_navigation import odometry_step
    position=np.array([1.,2.])
    np.testing.assert_array_equal(odometry_step(position,0,.5,.02),position)

def test_gear_load_is_continuous_near_stall():
    from experiments.drive_navigation import gearbox_load
    assert abs(gearbox_load(3,1e-9)-gearbox_load(3,-1e-9))<1e-8

def test_steep_start_integrates_without_stall_discontinuity():
    result,trace=motor_case('grade30',grade_deg=30)
    assert np.isfinite(trace).all()
