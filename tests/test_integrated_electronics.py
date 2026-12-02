"""Small contract checks only: no EXP-009 matrix or ngspice execution here."""
from copy import deepcopy
import importlib
import json
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def model():
    return importlib.import_module("experiments.integrated_electronics")


def test_reference_has_complete_unique_pins_and_explicit_unknown_budget():
    m = model()
    inputs = m.load_inputs()
    report = m.validate_inputs(inputs)
    assert report["bom_references"] == 132
    assert report["component_pins"] == 429
    assert report["gpio_assignments"] == 21
    assert report["hardware_qualified"] is False
    assert report["aon_ldo_budget"] == "unknown"
    assert report["unpopulated_buck_alternatives"] == ["TPS54302", "TPS56637"]


def test_duplicate_pin_and_wrong_receiving_domain_are_rejected():
    m = model()
    inputs = m.load_inputs()
    duplicate = deepcopy(inputs)
    duplicate["pins"].append(dict(duplicate["pins"][0]))
    with pytest.raises(ValueError, match="duplicate component pin"):
        m.validate_inputs(duplicate)
    wrong = deepcopy(inputs)
    next(p for p in wrong["pins"] if p["reference"] == "U10" and p["pin"] == "8")["net"] = "3V3_AON"
    with pytest.raises(ValueError, match="U10.8"):
        m.validate_inputs(wrong)


def test_direct_five_volt_gpio_and_missing_inhibit_resistor_are_rejected():
    m = model()
    inputs = m.load_inputs()
    wrong = deepcopy(inputs)
    next(p for p in wrong["pins"] if p["reference"] == "M1" and p["pin"] == "GPIO7")["net"] = "5V_AON"
    with pytest.raises(ValueError, match="GPIO"):
        m.validate_inputs(wrong)
    missing = deepcopy(inputs)
    missing["pins"] = [p for p in missing["pins"] if p["reference"] != "R_PERMITPD"]
    with pytest.raises(ValueError, match="R_PERMITPD"):
        m.validate_inputs(missing)


def test_supply_drop_and_discharge_limiting_cases_preserve_failures():
    m = model()
    assert m.load_voltage(5.0, 0.0, 0.055) == 5.0
    assert m.load_voltage(4.8, 2.5, 0.055) == pytest.approx(4.6625)
    assert m.discharge_time(5, .3, 1000, 0) == 0
    assert m.discharge_time(5, .3, 1000, .0068) == pytest.approx(19.131192874)
    with pytest.raises(ValueError):
        m.discharge_time(5, 0, 1000, .001)


def test_reset_retains_pi_and_completion_requires_requested_generation():
    m = model()
    s = m.HostState()
    s = m.transition(s, {"event": "power_on", "generation": 1})
    s = m.transition(s, {"event": "interface_recover", "generation": 1,
                         "rail_good": True, "outputs_safe": True})
    s = m.transition(s, {"event": "ready"})
    s = m.transition(s, {"event": "rearm"})
    assert s.pi_power and s.actuator
    s = m.transition(s, {"event": "esp_reset"})
    assert s.pi_power and not s.actuator and not s.interface_enabled
    s = m.transition(s, {"event": "complete", "generation": 1})
    assert not s.completion_valid
    s = m.transition(s, {"event": "shutdown_request"})
    s = m.transition(s, {"event": "complete", "generation": 0})
    assert not s.completion_valid
    s = m.transition(s, {"event": "interface_recover", "generation": 1,
                         "rail_good": True, "outputs_safe": True})
    s = m.transition(s, {"event": "complete", "generation": 1})
    s = m.transition(s, {"event": "normal_cut"})
    assert not s.pi_power and s.clean_cut


def test_observation_rejects_stale_future_frame_and_sequence():
    m = model()
    observation = dict(capture_ms=900, received_ms=1000, frame="map", sequence=2, valid=True)
    assert m.accept_observation(observation, now_ms=1050, last_sequence=1)
    assert not m.accept_observation(observation, now_ms=2000, last_sequence=1)
    assert not m.accept_observation(dict(observation, frame="camera"), now_ms=1050, last_sequence=1)
    assert not m.accept_observation(dict(observation, capture_ms=1100), now_ms=1050, last_sequence=1)
    assert not m.accept_observation(observation, now_ms=1050, last_sequence=2)


def test_decks_declare_generic_current_limit_and_preserve_failure_inventory():
    m = model()
    cases = m.circuit_cases(m.load_inputs()["protocol"])
    assert {c["name"] for c in cases} >= {"rail_nominal", "rail_tolerance_low", "rail_source_sag", "inrush_6800uF", "discharge_6800uF"}
    inrush = next(c for c in cases if c["name"] == "inrush_6800uF")
    assert "Bswitch" in inrush["body"] and "min(" in inrush["body"]
    assert ".model" not in inrush["body"].lower()
    assert inrush["stop"] > .03


def test_logical_svg_and_manifest_do_not_execute_models(tmp_path):
    m = model()
    inputs = m.load_inputs()
    m.render_wiring(inputs, tmp_path)
    for name in ["overview.svg", "logical-breadboard.svg"]:
        text = (tmp_path / name).read_text()
        assert "logical" in text.lower()
        assert "<svg" in text
    manifest = m.input_manifest()
    assert "configs/integrated-electronics/bom.csv" in manifest["input_sha256"]
    assert all(len(v) == 64 for v in manifest["input_sha256"].values())
    json.dumps(manifest, allow_nan=False)


def test_health_recovery_never_rearms_and_stale_observation_inhibits():
    m = model()
    state = m.HostState(phase="RUNNING", pi_power=True, actuator=True, interface_enabled=True)
    state = m.transition(state, {"event": "observation_stale"})
    assert not state.actuator and state.pi_power
    state = m.transition(state, {"event": "health_recovered"})
    assert state.fault == "" and not state.actuator
    state = m.transition(state, {"event": "rearm"})
    assert state.actuator


def test_nonfinite_observation_timestamp_is_rejected():
    m = model()
    assert not m.accept_observation(dict(capture_ms=float("nan"), received_ms=1000,
                                         frame="map", sequence=2, valid=True),
                                     now_ms=1050, last_sequence=1)


@pytest.mark.parametrize("fault", ["esp_reset", "heartbeat_lost"])
def test_disabled_completion_requires_safe_generation_matched_interface_recovery(fault):
    m = model()
    state = m.HostState(phase="RUNNING", pi_power=True, actuator=True,
                        interface_enabled=True, generation=4)
    state = m.transition(state, {"event": fault})
    state = m.transition(state, {"event": "shutdown_request"})
    state = m.transition(state, {"event": "complete", "generation": 4})
    assert not state.completion_valid, "U12 cannot deliver completion with its OE disabled"
    for invalid in [dict(generation=3, rail_good=True, outputs_safe=True),
                    dict(generation=4, rail_good=False, outputs_safe=True),
                    dict(generation=4, rail_good=True, outputs_safe=False)]:
        state = m.transition(state, dict(event="interface_recover", **invalid))
        assert not state.interface_enabled
    state = m.transition(state, dict(event="interface_recover", generation=4,
                                     rail_good=True, outputs_safe=True))
    assert state.interface_enabled and not state.actuator and state.fault == fault
    state = m.transition(state, {"event": "complete", "generation": 4})
    state = m.transition(state, {"event": "normal_cut"})
    assert state.clean_cut and not state.pi_power


def test_more_than_four_successful_normal_cycles_do_not_exhaust_boot_retry_budget():
    m = model()
    state = m.HostState()
    for generation in range(1, 7):
        for event in [dict(event="power_on", generation=generation),
                      dict(event="interface_recover", generation=generation,
                           rail_good=True, outputs_safe=True),
                      dict(event="ready"), dict(event="shutdown_request"),
                      dict(event="complete", generation=generation), dict(event="normal_cut")]:
            state = m.transition(state, event)
        assert state.phase == "OFF" and state.clean_cut and state.fault == ""
        assert state.attempts == 0


def test_successful_retry_clears_only_recoverable_boot_fault_after_real_ready_path():
    m = model()
    state = m.transition(m.HostState(), dict(event="power_on", generation=1))
    state = m.transition(state, dict(event="boot_timeout"))
    assert state.attempts == 1 and state.fault == "forced_cut:boot_timeout"
    state = m.transition(state, dict(event="power_on", generation=2))
    state = m.transition(state, dict(event="ready"))
    assert state.phase == "BOOTING", "application-ready is not observable with interface disabled"
    state = m.transition(state, dict(event="interface_recover", generation=2,
                                     rail_good=True, outputs_safe=True))
    assert state.fault == "forced_cut:boot_timeout" and not state.actuator
    state = m.transition(state, dict(event="ready"))
    assert state.phase == "RUNNING" and state.fault == "" and state.attempts == 0
    state = m.transition(state, dict(event="rearm"))
    assert state.actuator
    hard_fault = m.HostState(phase="FAULT", fault="forced_cut:shutdown_timeout")
    hard_fault = m.transition(hard_fault, dict(event="power_on", generation=1))
    assert hard_fault.phase == "FAULT" and not hard_fault.pi_power
    assert hard_fault.fault == "forced_cut:shutdown_timeout"


def test_preregistered_lifecycle_cases_include_receive_recovery_before_ready():
    m = model()
    cases = m._host_cases()
    assert len(cases) == 20
    assert "six_normal_power_cycles" in cases
    assert "boot_retry_then_ready" in cases
    assert "reset_shutdown_interface_recovery" in cases
    for name, events in cases.items():
        for index, event in enumerate(events):
            if event["event"] == "ready":
                assert any(e["event"] == "interface_recover" for e in events[:index]), name
