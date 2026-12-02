"""EXP-009 generic electronics reference checks; never a vendor circuit model.

Import, metadata checks and deck construction do not execute the experiment.
The integration owner must preregister and freeze inputs before calling run().
"""
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
import csv
import json
import math
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "integrated-electronics"


def load_inputs():
    def read_csv(name):
        with (CONFIG / name).open(newline="") as handle:
            return list(csv.DictReader(handle))
    return {"bom": read_csv("bom.csv"), "pins": read_csv("pin-net-map.csv"),
            "design": json.loads((CONFIG / "design.json").read_text()),
            "protocol": json.loads((CONFIG / "protocol.json").read_text())}


def validate_inputs(inputs):
    """Check explicit contract and pad connectivity, not manufacturability/ERC."""
    bom, pins, design = inputs["bom"], inputs["pins"], inputs["design"]
    refs = [part["reference"] for part in bom]
    if len(refs) != len(set(refs)):
        raise ValueError("duplicate BOM reference")
    pin_keys = [(p["reference"], p["pin"]) for p in pins]
    if len(pin_keys) != len(set(pin_keys)):
        raise ValueError("duplicate component pin")
    mapping = {key: p["net"] for key, p in zip(pin_keys, pins)}
    for p in pins:
        if p["reference"] not in refs:
            raise ValueError("pin without BOM reference: " + p["reference"])
    gpio = [p["esp_gpio"] for p in pins if p["reference"] == "M1" and p["esp_gpio"].isdigit()]
    if len(gpio) != len(set(gpio)):
        raise ValueError("duplicate GPIO assignment")
    prohibited = {str(n) for n in design["reserved_gpio"]}
    if prohibited.intersection(gpio):
        raise ValueError("reserved GPIO used")
    for p in pins:
        if p["reference"] == "M1" and p["pin"].startswith("GPIO"):
            if p["domain"] != "3V3_AON" or p["net"].startswith(("5V", "VBAT", "SERVO_")):
                raise ValueError("GPIO attached to incompatible voltage domain")

    required = {
        ("M1", "GPIO7"): "ESC_PWM_RAW", ("M1", "GPIO8"): "STEER_PWM_RAW",
        ("M1", "GPIO9"): "ACTUATOR_PERMIT_REQ", ("M1", "GPIO18"): "STOP_OK",
        ("M1", "GPIO17"): "ESP_WATCHDOG_TICK", ("M1", "GPIO42"): "ACT_LATCH_Q",
        ("M1", "GPIO1"): "PI_IF_ENABLE", ("J_CTRL", "23"): "ACT_LATCH_Q",
        ("U10", "8"): "3V3_PI", ("U10", "6"): "PI_RX_3V3",
        ("U11", "8"): "3V3_AON", ("U11", "6"): "PI_TX_TO_ESP",
        ("U11", "3"): "PI_APP_HEARTBEAT", ("U12", "6"): "PI_OFF_COMPLETE",
        ("U6", "1"): "AON_POR_N", ("U6", "2"): "GND",
        ("U7", "1"): "PI_5V_GOOD", ("U7", "2"): "GND",
        ("U8", "4"): "POWER_FAULT_N", ("U8", "6"): "5V_PI",
        ("U2", "13"): "PI_LATCH_CLR_N", ("U13", "4"): "AON_POR_N",
        ("U13", "5"): "PI_OFF_REQ_N", ("U1", "1"): "PWM_OE_N",
        ("R_PERMITPD", "1"): "ACTUATOR_PERMIT_REQ", ("R_PERMITPD", "2"): "GND",
        ("R_OE", "1"): "5V_AON", ("R_OE", "2"): "PWM_OE_N",
        ("R_ONPD", "2"): "GND", ("R_OFFPD", "2"): "GND",
        ("R_IFPD", "2"): "GND", ("S_RESET", "1"): "ESP_EN",
        ("S_STOP", "a2"): "ESC_BAT_PLUS", ("S_STOP", "b2"): "STOP_OK"}
    for key, net in required.items():
        if mapping.get(key) != net:
            raise ValueError(f"required connectivity {key[0]}.{key[1]} must be {net}")
    expected_pins = {"U1": 14, "U2": 14, "U3": 14, "U4": 14, "U5": 9,
                     "U6": 6, "U7": 6, "U8": 10, "U9": 10, "U10": 8,
                     "U11": 8, "U12": 8, "U13": 14}
    for ref, count in expected_pins.items():
        if sum(p["reference"] == ref for p in pins) != count:
            raise ValueError(f"incomplete pin declaration for {ref}")
    for part in bom:
        if part["population"] != "selected" or int(part["quantity"]) <= 0:
            raise ValueError("baseline must not count unpopulated alternatives")
        if any(name in part["manufacturer_part"] for name in ("TPS54302", "TPS56637")):
            raise ValueError("unpopulated native buck counted in module baseline")
    # Logical net buses join identical labels. This intentionally does not infer
    # breadboard rows, wire ampacity, PCB copper, or IC internal behavior.
    groups = defaultdict(list)
    for p in pins:
        if not p["net"].startswith("NC_"):
            groups[p["net"]].append(f'{p["reference"]}.{p["pin"]}')
    for net in ("ACTUATOR_PERMIT_REQ", "STOP_OK", "PWM_OE_N", "PI_LATCH_CLR_N"):
        minimum = 2 if net == "PI_LATCH_CLR_N" else 3
        if len(groups[net]) < minimum:
            raise ValueError("missing logical breadboard connection: " + net)
    return {"bom_references": len(refs), "component_pins": len(pins),
            "gpio_assignments": len(gpio), "logical_net_buses": len(groups),
            "hardware_qualified": False, "aon_ldo_budget": "unknown",
            "unknown_mass_references": [p["reference"] for p in bom if p["mass_g"] == "unknown"],
            "unknown_fuse_ratings": [p["reference"] for p in bom if p["reference"].startswith("F_")],
            "unpopulated_buck_alternatives": ["TPS54302", "TPS56637"],
            "rail_budget": {"logic_module_typical_capacity_a": 2.5,
                            "compute_module_typical_capacity_a": 5.0,
                            "pi_supply_recommendation_a": 2.5,
                            "aon_radio_gnss_logic_peak_a": "unknown",
                            "qualified_capacity_at_6v_a": "unknown",
                            "fuse_wire_contact_coordination": "unknown"},
            "limits": "Logical connectivity only; no electrical-rule or ampacity qualification"}


def load_voltage(source_v, current_a, resistance_ohm):
    if min(source_v, current_a, resistance_ohm) < 0:
        raise ValueError("negative rail parameter")
    return source_v - current_a * resistance_ohm


def discharge_time(initial_v, final_v, resistance_ohm, capacitance_f):
    if not 0 < final_v <= initial_v or resistance_ohm < 0 or capacitance_f < 0:
        raise ValueError("invalid discharge parameter")
    return resistance_ohm * capacitance_f * math.log(initial_v / final_v)


@dataclass(frozen=True)
class HostState:
    phase: str = "OFF"
    pi_power: bool = False
    actuator: bool = False
    interface_enabled: bool = False
    generation: int = 0
    completion_valid: bool = False
    clean_cut: bool = False
    attempts: int = 0  # Consecutive failed boots, never lifetime normal cycles.
    fault: str = ""


def transition(state, event):
    """Small declared host contract, not Pi firmware or asynchronous gate timing."""
    kind = event["event"]
    if kind == "power_on":
        # Automatic retry is allowed only for the explicitly recoverable boot
        # timeout. Other power/OS/switch faults need a separate reviewed action.
        if state.pi_power or state.phase not in ("OFF", "FAULT"):
            return state
        if state.fault not in ("", "forced_cut:boot_timeout"):
            return state
        if state.attempts >= 3:
            return replace(state, fault="retry_limit", actuator=False)
        return replace(state, phase="BOOTING", pi_power=True, actuator=False,
                       interface_enabled=False, completion_valid=False,
                       clean_cut=False, generation=event["generation"])
    if kind == "interface_recover":
        # GPIO1 enables both receive and transmit buffers in this hardware.
        # Confirm rail-good and safe UART/control defaults before enabling it;
        # this does not rearm motion or erase the reason for entering recovery.
        if (state.pi_power and state.phase in ("BOOTING", "RUNNING", "SHUTTING_DOWN")
                and event.get("generation") == state.generation
                and event.get("rail_good") is True and event.get("outputs_safe") is True):
            return replace(state, interface_enabled=True, actuator=False)
        return state
    if kind == "ready" and state.phase == "BOOTING" and state.interface_enabled:
        if state.fault in ("", "forced_cut:boot_timeout"):
            return replace(state, phase="RUNNING", attempts=0, fault="")
        return state
    if kind == "rearm" and state.phase == "RUNNING" and not state.fault:
        return replace(state, actuator=True)
    if kind in ("esp_reset", "watchdog", "physical_stop", "heartbeat_lost", "observation_stale"):
        return replace(state, actuator=False, interface_enabled=False,
                       fault=kind, completion_valid=False)
    if (kind == "health_recovered" and state.phase == "RUNNING"
            and state.fault in ("esp_reset", "watchdog", "physical_stop", "heartbeat_lost", "observation_stale")):
        return replace(state, fault="", actuator=False)
    if kind == "shutdown_request" and state.pi_power:
        return replace(state, phase="SHUTTING_DOWN", actuator=False, completion_valid=False)
    if kind == "complete":
        valid = (state.phase == "SHUTTING_DOWN" and state.pi_power
                 and state.interface_enabled and event.get("generation") == state.generation)
        return replace(state, completion_valid=state.completion_valid or valid)
    if kind == "normal_cut":
        if state.phase == "SHUTTING_DOWN" and state.completion_valid:
            return replace(state, phase="OFF", pi_power=False, interface_enabled=False,
                           actuator=False, clean_cut=True)
        return replace(state, fault="cut_rejected", actuator=False)
    if kind in ("boot_timeout", "shutdown_timeout", "aon_loss", "switch_stuck_off"):
        return replace(state, phase="FAULT", pi_power=False, interface_enabled=False,
                       actuator=False, clean_cut=False, completion_valid=False,
                       attempts=state.attempts + int(kind == "boot_timeout" and state.phase == "BOOTING"),
                       fault="forced_cut:" + kind)
    if kind == "switch_stuck_on":
        return replace(state, phase="FAULT", pi_power=True, interface_enabled=False,
                       actuator=False, clean_cut=False, fault="switch_stuck_on")
    return state


def accept_observation(observation, *, now_ms, last_sequence, max_age_ms=500,
                       clock_error_ms=20, expected_frame="map"):
    try:
        age = now_ms - observation["capture_ms"]
        return bool(observation["valid"] and observation["frame"] == expected_frame
                    and observation["sequence"] > last_sequence
                    and -clock_error_ms <= age <= max_age_ms
                    and observation["received_ms"] <= now_ms + clock_error_ms
                    and observation["capture_ms"] <= observation["received_ms"] + clock_error_ms)
    except (KeyError, TypeError):
        return False


def circuit_cases(protocol):
    """Construct exact generic decks; this function never invokes ngspice."""
    p = protocol["parameters"]
    cases = []
    for name, output, path, pack in [("rail_nominal", 5.0, 0.0, 7.4),
                                     ("rail_tolerance_low", 4.8, .05, 7.4),
                                     ("rail_source_sag", 5.0, .2, 6.0)]:
        body = f"""* Generic finite-impedance rails; NOT vendor line/load model.
Vpack raw 0 {pack}
Rpack raw battery 0.08
Idrive battery 0 PWL(0 .5 .04 .5 .04001 8.5 .08 8.5 .08001 .5 .12 .5)
Bcompute reg 0 V=max(0,min({output},v(battery)-1.2))
Rpath reg shunt {path + .010}
Refuse shunt pi .045
Cpi pi 0 1000u
Ipi pi 0 PWL(0 .1 .02 .1 .02001 2.5 .12 2.5)
Baon aon5 0 V=max(0,min(5,v(battery)-1))
Blogic logic 0 V=max(0,min(3.3,v(aon5)-.4))
Rlogic logic 0 11
"""
        cases.append(dict(name=name, family="rail", body=body,
                          vectors=["v(pi)", "v(logic)", "v(battery)"],
                          stop=.12, step=.00001, expected="PASS" if name == "rail_nominal" else "FAIL",
                          assumptions={"regulator_v": output, "external_path_ohm": path,
                                       "pack_v": pack, "pack_ohm": .08, "drive_disturbance_a": [0.5, 8.5]}))
    for cap in (22, 1000, 6800):
        slew_s = 5 / p["efuse_nominal_slew_V_per_ms"] / 1000
        body = f"""* Generic one-way current-limited controlled path; no TI macro-model.
Vreg reg 0 5
Rsource reg feed .05
Vmeasure feed switchin 0
Vramp ramp 0 PWL(0 0 .01 0 {.01 + slew_s} 5 .2 5)
Bswitch switchin pi I=min({p['efuse_nominal_current_limit_A']},max((min(v(ramp),v(switchin))-v(pi))/.045,0))
Cpi pi 0 {cap}u
Ipi pi 0 .1
Rbleed pi 0 1000
Rstart pi 0 1G
"""
        # An enabled ideal constant-current load could drag a disabled rail
        # negative; use voltage-dependent startup current instead.
        body = body.replace("Ipi pi 0 .1", "Bload pi 0 I=.1*min(1,max(v(pi)/.3,0))")
        cases.append(dict(name=f"inrush_{cap}uF", family="inrush", body=body,
                          vectors=["v(pi)", "i(vmeasure)"], stop=.2, step=.00001,
                          expected="reported_not_qualified", assumptions={"capacitance_uF": cap,
                          "nominal_ramp_s": slew_s, "current_limit_a": p["efuse_nominal_current_limit_A"]}))
        body = f"""* Passive RC discharge only; no Pi residual load or Ioff leakage claim.
Cpi pi 0 {cap}u IC=5
Rbleed pi 0 1000
.ic v(pi)=5
"""
        cases.append(dict(name=f"discharge_{cap}uF", family="discharge", body=body,
                          vectors=["v(pi)"], stop=25, step=.01,
                          expected="FAIL" if cap == 6800 else "PASS",
                          assumptions={"capacitance_uF": cap, "bleed_ohm": 1000}))
    return cases


def render_wiring(inputs, output_dir):
    """Render all declared net buses; no invented physical breadboard geometry."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    for pin in inputs["pins"]:
        if not pin["net"].startswith("NC_"):
            groups[pin["net"]].append(f'{pin["reference"]}.{pin["pin"]}')
    rows = sorted(groups.items())
    # Conservative height leaves room for token-boundary wrapping.
    height = 110 + sum(30 + 17 * (1 + math.ceil(len("  ".join(ps)) / 85)) for _, ps in rows)
    chunks = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}">',
              '<rect width="100%" height="100%" fill="#f7f8fa"/>',
              '<g font-family="monospace" font-size="13" fill="#172335">',
              '<text x="25" y="30" font-size="20">Logical breadboard net buses — not physical rows or routes</text>',
              '<text x="25" y="55">Identical net labels connect. Power paths require rated external harnesses/soldered islands.</text>']
    y = 90
    for net, pads in rows:
        chunks.append(f'<text x="25" y="{y}" font-weight="bold">{escape(net)}</text>')
        # Wrap on pin tokens so identifiers remain readable.
        lines, line = [], ""
        for pad in pads:
            if len(line) + len(pad) > 105:
                lines.append(line); line = ""
            line += pad + "  "
        lines.append(line)
        for text in lines:
            y += 17
            chunks.append(f'<text x="60" y="{y}">{escape(text)}</text>')
        y += 30
    chunks.append('</g></svg>')
    (output_dir / "logical-breadboard.svg").write_text("\n".join(chunks))
    overview = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="640" viewBox="0 0 1100 640">',
                '<rect width="100%" height="100%" fill="#f7f8fa"/>',
                '<g font-family="sans-serif" fill="#172335">',
                '<text x="25" y="35" font-size="24">Integrated electronics logical overview</text>',
                '<text x="25" y="62" font-size="15">Generated from declared component/net data; no physical placement or current qualification</text>']
    for i, ref in enumerate(["REG1", "M1", "GNSS1", "U1", "U2", "U5", "REG2", "U8", "PI1", "CAM1"]):
        x, y = 25 + (i % 2) * 535, 90 + (i // 2) * 105
        part = next(p for p in inputs["bom"] if p["reference"] == ref)
        connected = sorted({p["net"] for p in inputs["pins"] if p["reference"] == ref and not p["net"].startswith("NC_")})
        overview += [f'<rect x="{x}" y="{y}" width="510" height="92" rx="6" fill="white" stroke="#7991a9"/>',
                     f'<text x="{x+12}" y="{y+23}" font-size="16">{escape(ref+" — "+part["manufacturer_part"])}</text>']
        label = ", ".join(connected)
        for j in range(0, min(len(label), 150), 65):
            overview.append(f'<text x="{x+12}" y="{y+45+(j//65)*16}" font-size="12">{escape(label[j:j+65])}</text>')
    overview.append('</g></svg>')
    (output_dir / "overview.svg").write_text("\n".join(overview))
    _write_csv(output_dir / "logical-net-buses.csv", [dict(net=net, component_pins=";".join(pads)) for net, pads in rows])


def input_manifest():
    paths = sorted(CONFIG.glob("*")) + [Path(__file__), ROOT / "experiments" / "electrical.py",
                                        ROOT / "docs" / "integrated-electronics" / "design-protocol.md"]
    return {"input_sha256": {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest()
                              for p in paths if p.is_file()},
            "python": sys.version, "platform": platform.platform(),
            "model_kind": "generic behavioral assumptions; no vendor macro-model"}


def _write_csv(path, rows):
    if not rows:
        return
    with Path(path).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def _host_cases():
    on = {"event": "power_on", "generation": 1}
    recover = {"event": "interface_recover", "generation": 1,
               "rail_good": True, "outputs_safe": True}
    ready, rearm = {"event": "ready"}, {"event": "rearm"}
    shutdown = {"event": "shutdown_request"}
    complete = {"event": "complete", "generation": 1}
    cut = {"event": "normal_cut"}
    boot = [on, recover, ready]
    cases = {
        "normal_shutdown": boot + [shutdown, complete, cut],
        "startup_completion_noise": [on, complete, cut],
        "stale_completion": boot + [shutdown, {"event": "complete", "generation": 0}, cut],
        "esp_reset_pi_running": boot + [rearm, {"event": "esp_reset"}],
        "heartbeat_lost": boot + [rearm, {"event": "heartbeat_lost"}, cut],
        "watchdog_hardware_inhibit": boot + [rearm, {"event": "watchdog"}],
        "physical_stop": boot + [rearm, {"event": "physical_stop"}],
        "observation_stale": boot + [rearm, {"event": "observation_stale"}],
        "recovery_requires_rearm": boot + [rearm, {"event": "physical_stop"},
                                    {"event": "health_recovered"}],
        "boot_never_ready": [on, {"event": "boot_timeout"}],
        "shutdown_never_complete": boot + [shutdown, {"event": "shutdown_timeout"}],
        "switch_stuck_on": boot + [shutdown, complete, {"event": "switch_stuck_on"}],
        "switch_stuck_off": [on, {"event": "switch_stuck_off"}],
        "retry_limit": [on, {"event": "boot_timeout"}, dict(on, generation=2),
                        {"event": "boot_timeout"}, dict(on, generation=3),
                        {"event": "boot_timeout"}, dict(on, generation=4)],
        "aon_power_loss_forced_cut": boot + [{"event": "aon_loss"}],
        "disabled_completion": boot + [{"event": "esp_reset"}, shutdown, complete],
        "reset_shutdown_interface_recovery": boot + [rearm, {"event": "esp_reset"}, shutdown,
                                                      complete, recover, complete, cut],
        "heartbeat_shutdown_interface_recovery": boot + [rearm, {"event": "heartbeat_lost"}, shutdown,
                                                          complete, recover, complete, cut],
        "boot_retry_then_ready": [on, {"event": "boot_timeout"}, dict(on, generation=2),
                                   dict(recover, generation=2), ready, rearm]}
    cases["six_normal_power_cycles"] = []
    for generation in range(1, 7):
        cases["six_normal_power_cycles"] += [dict(on, generation=generation),
                                              dict(recover, generation=generation), ready,
                                              shutdown, dict(complete, generation=generation), cut]
    return cases


def _run_host(output_dir):
    outcomes = {}
    for name, events in _host_cases().items():
        state, rows = HostState(), []
        for step, event in enumerate(events):
            state = transition(state, event)
            rows.append(dict(step=step, event=event["event"], **asdict(state)))
        _write_csv(output_dir / ("host-" + name + ".csv"), rows)
        # Each expectation is a declared state property, not a hardware result.
        if name in {"normal_shutdown", "reset_shutdown_interface_recovery",
                    "heartbeat_shutdown_interface_recovery", "six_normal_power_cycles"}:
            passed = state.clean_cut and not state.pi_power
            if name == "six_normal_power_cycles":
                passed = passed and state.attempts == 0 and not state.fault
        elif name == "disabled_completion":
            passed = state.pi_power and not state.completion_valid and not state.interface_enabled
        elif name == "boot_retry_then_ready":
            passed = (state.phase == "RUNNING" and state.attempts == 0
                      and state.actuator and not state.fault)
        elif name in {"startup_completion_noise", "stale_completion", "heartbeat_lost"}:
            passed = state.pi_power and not state.clean_cut and not state.actuator
        elif name in {"esp_reset_pi_running", "watchdog_hardware_inhibit", "physical_stop",
                      "observation_stale", "recovery_requires_rearm"}:
            passed = state.pi_power and not state.actuator and not state.interface_enabled
        elif name == "switch_stuck_on":
            passed = state.pi_power and not state.actuator and bool(state.fault)
        elif name == "retry_limit":
            passed = state.attempts == 3 and state.fault == "retry_limit" and not state.actuator
        else:
            passed = not state.pi_power and not state.clean_cut and state.fault.startswith("forced_cut:")
        outcomes[name] = dict(accepted=passed, final=asdict(state))
    base = dict(capture_ms=900, received_ms=1000, frame="map", sequence=2, valid=True)
    observations = [("fresh", base, 1050, 1, True), ("stale", base, 2000, 1, False),
                    ("future", dict(base, capture_ms=1200), 1050, 1, False),
                    ("wrong_frame", dict(base, frame="camera"), 1050, 1, False),
                    ("replayed", base, 1050, 2, False),
                    ("invalid", dict(base, valid=False), 1050, 1, False)]
    rows = []
    for name, obs, now, sequence, expected in observations:
        actual = accept_observation(obs, now_ms=now, last_sequence=sequence)
        rows.append(dict(case=name, **obs, now_ms=now, previous_sequence=sequence,
                         accepted=actual, expected=expected, contract_pass=actual == expected))
    _write_csv(output_dir / "fresh-observations.csv", rows)
    return dict(lifecycle=outcomes, observations=rows)


def run(output_dir: Path):
    """Execute registered EXP-009 into a NEW output folder, preserving failures."""
    from experiments.electrical import simulate
    import numpy as np
    import matplotlib.pyplot as plt

    output_dir = Path(output_dir).resolve()
    if output_dir == ROOT or (output_dir.exists() and any(output_dir.iterdir())):
        raise FileExistsError("Use a new empty output folder; existing evidence is never overwritten")
    inputs = load_inputs()
    validation = validate_inputs(inputs)
    if validation["bom_references"] != 132 or validation["component_pins"] != 429:
        raise ValueError("Reference changed; revise preregistration before running")
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = dict(input_manifest(), started_utc=datetime.now(timezone.utc).isoformat())
    version = subprocess.run([shutil.which("ngspice") or "ngspice", "--version"],
                             text=True, capture_output=True, check=True)
    manifest["ngspice_version"] = version.stdout + version.stderr
    manifest["numpy_version"] = np.__version__
    import matplotlib
    manifest["matplotlib_version"] = matplotlib.__version__
    (output_dir / "run-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output_dir / "versions.txt").write_text(manifest["ngspice_version"] + "\n" + sys.version)
    render_wiring(inputs, output_dir)
    report = dict(model="generic behavioral equivalents; not vendor or measured hardware",
                  battery_energy_balance_valid=False,
                  energy_limit="Regulator behavioral sources do not draw converted power from the pack; imposed battery disturbance is independent. Do not infer battery energy, efficiency or temperature.",
                  hardware_qualified=False, metadata=validation, host=_run_host(output_dir), circuits={})
    fig, axes = plt.subplots(1, 3, figsize=(15, 4), constrained_layout=True)
    for case in circuit_cases(inputs["protocol"]):
        name = case["name"]
        try:
            data = simulate(name, case["body"], case["vectors"], output_dir,
                            stop=case["stop"], step=case["step"])
        except Exception as exc:
            report["circuits"][name] = dict(status="SIMULATOR_ERROR", error=str(exc), assumptions=case["assumptions"])
            (output_dir / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
            raise
        data = np.atleast_2d(data)
        headers = ["time_s"] + case["vectors"]
        np.savetxt(output_dir / (name + ".csv"), data, delimiter=",", header=",".join(headers), comments="")
        family = case["family"]
        if family == "rail":
            settled = data[data[:, 0] > .025]
            passed = bool(settled[:, 1].min() >= 4.75 and settled[:, 1].max() <= 5.25
                          and settled[:, 2].min() >= 3.0)
            metrics = dict(min_pi_v=float(settled[:, 1].min()), min_logic_v=float(settled[:, 2].min()))
            axes[0].plot(data[:, 0], data[:, 1], label=name)
        elif family == "inrush":
            passed = bool(data[:, 2].max() <= inputs["protocol"]["parameters"]["efuse_nominal_current_limit_A"] * 1.01
                          and data[-1, 1] >= 4.75)
            metrics = dict(peak_a=float(data[:, 2].max()), final_pi_v=float(data[-1, 1]))
            axes[1].plot(data[:, 0], data[:, 2], label=name)
        else:
            before = data[data[:, 0] <= 5.0]
            voltage = float(before[-1, 1])
            passed = bool(voltage < .3)
            metrics = dict(pi_at_5s_v=voltage, ideal_time_to_point3_s=discharge_time(5, .3, 1000, case["assumptions"]["capacitance_uF"] * 1e-6))
            axes[2].plot(data[:, 0], data[:, 1], label=name)
        report["circuits"][name] = dict(status="PASS" if passed else "FAIL", expected=case["expected"],
                                        assumptions=case["assumptions"], metrics=metrics,
                                        meaning="declared model criterion only; retain FAIL as evidence")
    for ax, title, ylabel in zip(axes, ["Generic rail drop", "Current-limited inrush", "Passive discharge"], ["V", "A", "V"]):
        ax.set(title=title, xlabel="time (s)", ylabel=ylabel)
        ax.grid(alpha=.2); ax.legend(fontsize=7)
    fig.suptitle("EXP-009 behavioral assumptions — no hardware qualification")
    fig.savefig(output_dir / "integrated-electronics.png", dpi=160)
    fig.savefig(output_dir / "integrated-electronics.svg")
    plt.close(fig)
    report["limitations"] = inputs["design"]["unresolved_blocks"]
    report["known_analytic_failure"] = dict(low_output_before_cable_v=load_voltage(4.8, 2.5, .055),
                                              large_cap_discharge_s=discharge_time(5, .3, 1000, .0068))
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps(run(ROOT / "results" / "integrated-electronics"), indent=2))
