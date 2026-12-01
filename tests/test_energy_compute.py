"""Conservation and supervisor failure tests; all workloads are assumed."""
from pathlib import Path
import sys
import importlib
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def model():
    return importlib.import_module("experiments.energy_compute")


def test_dark_battery_conserves_energy_with_discharge_loss():
    m = model()
    rows = m.integrate_battery([10.0] * 3600, [0.0] * 3600, 1, 100, 80, 20, .9, .8, 25)
    assert rows[-1]["energy_wh"] == pytest.approx(67.5)
    assert sum(r["battery_removed_wh"] for r in rows) == pytest.approx(12.5)
    assert sum(r["unserved_wh"] for r in rows) == 0


def test_battery_reserve_and_charge_clipping_preserve_conservation():
    m = model()
    rows = m.integrate_battery([100.0] * 20, [0.0] * 20, 3600, 100, 25, 20, .9, .8, 25)
    assert min(r["energy_wh"] for r in rows) == 20
    assert sum(r["served_wh"] for r in rows) == pytest.approx(4)
    assert sum(r["unserved_wh"] for r in rows) == pytest.approx(1996)
    charged = m.integrate_battery([0], [100], 3600, 100, 99, 20, .9, .8, 25)[0]
    assert charged["energy_wh"] == 100
    assert charged["battery_added_wh"] == 1
    assert charged["curtailed_wh"] == pytest.approx(100 - 1/.9)


def test_pvlib_zero_stc_and_temperature_derating():
    m = model()
    assert m.panel_power(10, 0, 25) == 0
    assert m.panel_power(10, 1000, 25) == pytest.approx(10)
    assert m.panel_power(10, 1000, 60) < m.panel_power(10, 1000, 25)


def test_sleep_break_even_includes_boot_and_shutdown_energy():
    m = model()
    expected = (6 * 30 + 3 * 10) / (4 - .01)
    assert m.sleep_break_even_s(4, .01, 6, 30, 3, 10) == pytest.approx(expected)
    short = m.pi_profile(np.arange(3600), .1, 120)
    long = m.pi_profile(np.arange(3600), .1, 900)
    assert short.mean() > long.mean()
    assert m.pi_profile(np.arange(10), 0, 900).max() == .01


def test_normal_shutdown_cuts_only_after_ack_and_primary_is_continuous():
    rows = model().simulate_supervisor("normal", 600)
    cuts = [r for r in rows if r["event"] == "clean_cut"]
    assert len(cuts) >= 2
    assert all(r["shutdown_ack"] and not r["physical_pi_power"] for r in cuts)
    assert all(r["esp32_on"] for r in rows)
    assert {"OFF", "BOOTING", "RUNNING", "SHUTTING_DOWN", "COOLDOWN"}.issubset({r["state"] for r in rows})


def test_hung_shutdown_is_explicit_forced_timeout():
    rows = model().simulate_supervisor("hung_shutdown", 240)
    forced = [r for r in rows if r["event"] == "forced_shutdown_timeout"]
    assert forced and all(not r["shutdown_ack"] and r["forced_cut"] for r in forced)


def test_hung_boot_retry_budget_latches_fault():
    rows = model().simulate_supervisor("hung_boot", 600)
    assert rows[-1]["state"] == "FAULT"
    assert max(r["boot_attempts"] for r in rows) == 3
    assert not rows[-1]["physical_pi_power"]


def test_stale_heartbeat_operator_kill_and_low_battery_shutdown():
    m = model()
    for name, event in [("stale_heartbeat", "stale_heartbeat"), ("operator_kill", "operator_kill"), ("low_battery", "low_battery")]:
        rows = m.simulate_supervisor(name, 300)
        assert event in {r["event"] for r in rows}
        assert all(r["esp32_on"] for r in rows)
        assert not rows[-1]["physical_pi_power"]


def test_welded_switch_retains_physical_power_after_off_command():
    rows = model().simulate_supervisor("switch_stuck_on", 300)
    assert any(not r["commanded_pi_power"] and r["physical_pi_power"] for r in rows)
    assert rows[-1]["state"] == "FAULT"
    assert rows[-1]["physical_pi_power"]


def test_cpu_deadlines_distinguish_feasible_and_overloaded_assumptions():
    m = model()
    baseline = m.simulate_cpu(1.0)
    overload = m.simulate_cpu(6.0)
    assert baseline["deadline_misses"] == 0
    assert 0 < baseline["utilization"] < 1
    assert overload["deadline_misses"] > 0
    assert m.offload_latency_s(False) > m.offload_latency_s(True)


def test_negative_energy_input_is_rejected():
    with pytest.raises(ValueError):
        model().integrate_battery([-1], [0], 1, 100, 80, 20, .9, .8, 25)


def test_normal_useful_work_restarts_only_at_next_scheduled_request():
    rows = model().simulate_supervisor("normal", 600)
    starts = [r["time_s"] for r in rows if r["event"] == "boot_requested"]
    assert starts == [1, 181, 361, 541]


def test_esp32_primary_keeps_normal_drive_permit_when_pi_is_off():
    rows = model().simulate_supervisor("normal", 600)
    assert all(r["motor_enable"] for r in rows if r["state"] == "OFF")
    fault = model().simulate_supervisor("hung_boot", 600)
    assert not fault[-1]["motor_enable"]


def test_battery_full_bus_energy_ledger_closes():
    m = model()
    solar = np.array([0, 20, 100, 0, 3, 50.0])
    rows = m.integrate_battery([5, 3, 5, 10, 7, 3], solar, 3600, 100, 80, 20, .9, .8, 25)
    assert 80 + solar.sum() == pytest.approx(rows[-1]["energy_wh"] + sum(
        r["served_wh"] + r["curtailed_wh"] + r["loss_wh"] for r in rows))
