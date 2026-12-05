"""Check the observed transients and independent energy and timing limits."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest


def model():
    assert importlib.util.find_spec("experiments.interconnect_electrical"), "stage 045 experiment missing"
    from experiments import interconnect_electrical
    return interconnect_electrical


def test_hardware_deadline_and_operating_thresholds():
    s = model().settings()
    assert s["deadline"] == pytest.approx(2**21 * 1e-6 * 237/50)
    assert s["ready"] == pytest.approx(0.405*(1+110/10))
    assert s["cut"] == pytest.approx(0.7*(1+47.5/10))
    assert s["restart"] == pytest.approx(0.8*(1+47.5/10))


def test_reserve_conservation_and_lifecycle_faults():
    e = model()
    result = {case:e.lifecycle(case)[0] for case in e.LIFECYCLE}
    assert result['held-fresh']['end']=='clean'
    assert result['source-recovery']['end']=='clean'
    assert result['fresh-esp-absent']['end']=='clean'
    assert result['unheld']['end']=='lost-control'
    assert result['main-healthy-esp-absent']['end']=='still-on'
    assert result['stale-boot']['end']=='never-started'
    assert result['aged-timeout']['end']=='undervoltage'
    assert result['corner-five-seconds']['end']=='undervoltage'
    assert result['never-ready']['end']=='never-started'
    assert result['stale-done']['end']=='timeout'
    assert result['rebound']['boot_edges']==1
    for row in result.values():
        assert row['energy_error_j'] < 0.02
        assert row['load_j'] <= row['capacitor_delta_j'] + 0.02


def test_real_ngspice_rail_inrush_and_isolation(tmp_path):
    e=model()
    def trace(case):
        return e.solve(case,tmp_path/case)
    normal, low = trace('rail-nominal'), trace('rail-low')
    assert normal[-1,2] >= 4.75 and low[-1,2] < 4.75
    a,b=trace('inrush-nominal'),trace('inrush-overload')
    assert a[:,2].max() < 3.05 and a[-1,1] >= 4.75
    assert b[:,2].max() <= 3.05 and b[-1,1] < 4.75
    safe, unsafe=trace('isolated-data'),trace('usb-injection')
    assert abs(safe[-1,2]) <= 11e-6 and abs(unsafe[-1,2]) > 0.01


def test_stop_and_manager_fault_controls(tmp_path):
    e=model()
    stop=e.solve('stop-reset',tmp_path/'stop')
    assert np.max(stop[(stop[:,0]>.022)&(stop[:,0]<.027),2]) < .1
    assert np.min(stop[(stop[:,0]>.022)&(stop[:,0]<.027),1]) > 5
    assert np.max(stop[stop[:,0]>.055,1]) < .1
    cases=e.qualifications()
    assert cases['ltc-empty-healthy']['qualified'] and not cases['ltc-low-bias']['qualified']
    assert not cases['bq33100-cold']['qualified']
    assert cases['reset-open-link']['charge_enabled'] is False
    assert cases['reset-retained-link']['charge_enabled']
    assert not cases['hot-wire-open']['permitted'] and not cases['cold-wire-open']['permitted']


def test_watchdog_without_operator_and_current_loop_deletions(tmp_path):
    e=model()
    watch=e.solve('stop-watchdog',tmp_path/'watch')
    assert watch[-1,0] >= .24
    assert watch[(watch[:,0]>.19)&(watch[:,0]<.21),2].min()>3
    assert watch[-1,1]>5 and watch[-1,2]<.1
    for case in ('returns-intact','returns-unplugged'):
        data=e.solve(case,tmp_path/case)
        assert data[-1,1]>7 and data[-1,4]>4.7
        assert data[-1,2]==pytest.approx(data[-1,1]/5*.04,rel=1e-4)
    unplug=e.solve('main-mate-open',tmp_path/'removed')
    assert abs(unplug[-1,1])<.001 and abs(unplug[-1,6])<1e-5
    for case in ('pack-forward-off','pack-reverse-off','assist-reverse'):
        assert abs(e.solve(case,tmp_path/case)[-1,2])<2e-8
    assert e.solve('pack-on',tmp_path/'on')[-1,1]>7.3
    assert e.solve('assist-body-diode',tmp_path/'diode')[-1,1]>6.5


def test_real_thermal_and_wetting_controls(tmp_path):
    e=model()
    for case in ('thermal-hot-open','thermal-cold-open','thermal-bias-lost','thermal-unplugged'):
        assert e.solve(case,tmp_path/case)[-1,3]<.1
    assert e.solve('thermal-healthy',tmp_path/'healthy')[-1,3]>3
    assert e.solve('thermal-stuck-high',tmp_path/'short')[-1,3]>3
    for case,expected in [('stop-wetting-6V',.244),('stop-wetting-8.4V',.428)]:
        _,v,ip,il=e.solve(case,tmp_path/case)[-1]
        assert 24*(-ip*v-il*3.3)==pytest.approx(expected,abs=.001)


def test_ngspice_reserve_discharge_matches_energy_and_cutoff(tmp_path):
    e=model()
    for case,c in [('reserve-fresh',20),('reserve-aged',12.6)]:
        data=e.solve(case,tmp_path/case)
        active=data[:,2]>=4.025
        cutoff=float(data[~active,0][0])
        assert 3<cutoff<10
        end=data[active][-1]
        released=.5*c*(data[0,1]**2-end[1]**2)
        delivered=6.03*end[0]
        assert delivered<released*.75 and delivered>released*.65
