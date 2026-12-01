"""Integration checks on real ngspice traces, not vendor model certification."""
from pathlib import Path
import importlib
import json
import sys
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def model():
    return importlib.import_module("experiments.electrical")


@pytest.fixture(scope="module")
def experiments(tmp_path_factory):
    out = tmp_path_factory.mktemp("electrical")
    return model().run(out), out


def test_separate_rails_survive_assumed_motor_pulse(experiments):
    report, _ = experiments
    assert report["rails"]["shared"]["logic_min_v"] < 3.0
    assert report["rails"]["separate"]["logic_min_v"] >= 3.0
    assert report["rails"]["separate"]["battery_min_v"] > 6.0


def test_slew_limits_capacitive_inrush_and_capacitance_matters(experiments):
    report, _ = experiments
    cases = report["inrush"]
    assert cases["fast_large"]["peak_a"] > 2 * cases["slow_large"]["peak_a"]
    assert cases["slow_large"]["peak_a"] > cases["slow_small"]["peak_a"]
    assert cases["slow_large"]["peak_a"] < 3.0
    assert all(4.9 < r["final_pi_v"] < 5.2 for r in cases.values())


def test_undervoltage_asserts_hardware_inhibit_before_logic_collapses(experiments):
    report, _ = experiments
    assert report["undervoltage"]["inhibit_time_s"] < report["undervoltage"]["logic_below_3v_time_s"]


def test_motor_gate_defaults_off_and_pi_latch_survives_esp_reset(experiments):
    report, out = experiments
    data = np.loadtxt(out / "interlocks.dat", skiprows=1)
    t, gate, pi = data[:, 0], data[:, 1], data[:, 2]
    assert gate[t < .005].max() < .1
    assert gate[(t > .021) & (t < .029)].max() < .1
    assert pi[(t > .021) & (t < .029)].min() > 3.0
    assert pi[t > .046].max() < .1
    assert report["interlocks"]["pi_retained_during_reset"]


def test_raw_evidence_and_json_summary_are_preserved(experiments):
    report, out = experiments
    json.dumps(report, allow_nan=False)
    for name in ("rails_shared", "rails_separate", "inrush_fast_large", "inrush_slow_large", "inrush_slow_small", "undervoltage", "interlocks"):
        assert (out / f"{name}.cir").exists()
        assert (out / f"{name}.log").stat().st_size > 100
        assert np.loadtxt(out / f"{name}.dat", skiprows=1).shape[0] > 100
    assert (out / "electrical-transients.png").exists()


def test_watchdog_inhibits_independently_of_operator_kill(experiments):
    report, out = experiments
    data = np.loadtxt(out / "watchdog_only.dat", skiprows=1)
    assert data[(data[:, 0] > .031) & (data[:, 0] < .037), 1].min() > 3
    assert data[(data[:, 0] > .039) & (data[:, 0] < .040), 1].max() < .1
    assert report["interlocks"]["watchdog_independently_inhibits"]
