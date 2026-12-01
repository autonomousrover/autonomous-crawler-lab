"""Assumption-driven battery/PV, switched-compute, and scheduler experiments.

No hardware is driven by this module. Power-switch behavior is a simulated plant,
separate from supervisor command. Values are loaded from a versioned JSON file.
"""
from __future__ import annotations

import csv
import heapq
import json
from pathlib import Path

import numpy as np
import pvlib

CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "energy_compute.json"


def config():
    return json.loads(CONFIG_PATH.read_text())


def panel_power(rating_w, poa_w_m2, cell_c):
    """PVWatts DC; temperature is an explicit input, never inferred from weather."""
    return np.maximum(0, pvlib.pvsystem.pvwatts_dc(
        np.asarray(poa_w_m2), np.asarray(cell_c), rating_w,
        config()["solar"]["gamma_pdc_per_c"]))


def integrate_battery(load_w, solar_w, dt_s, capacity_wh, initial_wh,
                      reserve_wh, charge_efficiency, discharge_efficiency,
                      charge_limit_w):
    """Bus-first solar allocation, then losses, rate limit and energy bounds.

    The reserve blocks simulated load delivery; unserved energy is explicit.
    It does not represent a BMS or prove that an ESP32 can stay on indefinitely.
    Row energies describe the interval ending at time_s.
    """
    load, solar = np.asarray(load_w, dtype=float), np.asarray(solar_w, dtype=float)
    if (load.shape != solar.shape or load.ndim != 1 or not np.isfinite(load).all()
            or not np.isfinite(solar).all() or np.any(load < 0) or np.any(solar < 0)
            or dt_s <= 0 or not 0 <= reserve_wh <= initial_wh <= capacity_wh
            or not 0 < charge_efficiency <= 1 or not 0 < discharge_efficiency <= 1
            or charge_limit_w < 0):
        raise ValueError("Invalid battery bounds, powers, timestep, or efficiencies")
    energy, rows = float(initial_wh), []
    hours = dt_s / 3600
    for i, (demand, source) in enumerate(zip(load, solar)):
        direct = min(demand, source) * hours
        deficit = max(0, demand - source) * hours
        removed = min(deficit / discharge_efficiency, max(0, energy - reserve_wh))
        battery_served = removed * discharge_efficiency
        surplus = max(0, source - demand) * hours
        accepted = min(surplus, charge_limit_w * hours,
                       max(0, capacity_wh - energy) / charge_efficiency)
        added = accepted * charge_efficiency
        energy += added - removed
        served = direct + battery_served
        rows.append({"time_s": (i + 1) * dt_s, "load_w": float(demand),
                     "solar_bus_w": float(source), "energy_wh": energy,
                     "soc_fraction": energy / capacity_wh,
                     "battery_added_wh": added, "battery_removed_wh": removed,
                     "served_wh": served, "unserved_wh": max(0, deficit-battery_served),
                     "curtailed_wh": surplus - accepted,
                     "loss_wh": removed - battery_served + accepted - added})
    return rows


def sleep_break_even_s(run_w, off_w, boot_w, boot_s, shutdown_w, shutdown_s):
    """Conservative off interval paying ALL transition energy from avoided run.

    A fair comparison over the same total wall time has a shorter break-even:
    transition energy minus always-on power during those transition seconds.
    This function deliberately reports a sufficient, conservative off interval.
    """
    if run_w <= off_w:
        return None
    return (boot_w * boot_s + shutdown_w * shutdown_s) / (run_w - off_w)


def pi_profile(times_s, useful_duty, cycle_s, settings=None):
    """Duty is useful RUNNING fraction; transitions add their own powered time."""
    p = settings or config()["pi"]
    t = np.asarray(times_s, dtype=float)
    if useful_duty == 0:
        return np.full_like(t, p["off_w"])
    if useful_duty == 1:
        # Always-on steady state; one initial boot is included in experiment totals.
        return np.where(t < p["boot_s"], p["boot_w"], p["run_w"])
    if not 0 < useful_duty < 1 or cycle_s <= 0:
        raise ValueError("Duty must be in [0,1] and cycle must be positive")
    run_s = useful_duty * cycle_s
    if p["boot_s"] + run_s + p["shutdown_s"] > cycle_s:
        raise ValueError("Cycle has no room for requested run duty and transitions")
    phase = t % cycle_s
    return np.select([phase < p["boot_s"], phase < p["boot_s"] + run_s,
                      phase < p["boot_s"] + run_s + p["shutdown_s"]],
                     [p["boot_w"], p["run_w"], p["shutdown_w"]], p["off_w"])


def simulate_supervisor(scenario="normal", duration_s=600, settings=None):
    """1 s software state-machine/plant model, with scenario fault injection.

    Clean shutdown acknowledgment is an assumed independent input. A heartbeat
    is not accepted as proof of clean shutdown. Fault requires operator reset
    (not simulated). ESP32 remains primary: routine Pi OFF does not stop motion;
    detected compute/power faults, low battery, and kill revoke drive permission.
    """
    s = settings or config()["supervisor"]
    valid = {"normal", "hung_boot", "hung_shutdown", "stale_heartbeat",
             "operator_kill", "low_battery", "switch_stuck_on"}
    if scenario not in valid:
        raise ValueError(f"Unknown supervisor scenario {scenario}")
    state, entered = "OFF", 0
    command, physical, killed, latch_after_shutdown = False, False, False, False
    attempts, failed_boots, last_heartbeat = 0, 0, None
    rows, next_request_s, mismatch_reported = [], 1, False
    for t in range(duration_s):
        event, ack, forced = "", False, False
        age = t - entered
        battery = (s["injected_low_fraction"] if scenario in {"low_battery", "switch_stuck_on"}
                   and t >= s["battery_drop_s"] else s["initial_battery_fraction"])
        if scenario == "operator_kill" and t >= s["operator_kill_s"]:
            killed = True
        request = t >= next_request_s
        if state == "OFF":
            if request and not killed and battery > s["low_battery_fraction"]:
                state, entered, command = "BOOTING", t, True
                attempts += 1
                event = "boot_requested"
        elif state == "BOOTING":
            if killed or battery <= s["low_battery_fraction"]:
                # An unbooted Pi cannot supply clean acknowledgment: timeout path.
                state, entered = "SHUTTING_DOWN", t
                latch_after_shutdown = killed
                event = "operator_kill" if killed else "low_battery"
            elif scenario != "hung_boot" and age >= s["boot_s"]:
                state, entered, last_heartbeat = "RUNNING", t, t
                failed_boots = 0
                event = "boot_ready"
            elif age >= s["boot_timeout_s"]:
                failed_boots += 1
                command, forced = False, True
                state = "FAULT" if failed_boots >= s["max_failed_boots"] else "COOLDOWN"
                entered, event = t, "forced_boot_timeout"
        elif state == "RUNNING":
            if not (scenario == "stale_heartbeat" and t >= s["heartbeat_stall_s"]):
                last_heartbeat = t
            reason = ("operator_kill" if killed else "low_battery" if
                      battery <= s["low_battery_fraction"] else "stale_heartbeat" if
                      t-last_heartbeat >= s["heartbeat_timeout_s"] else
                      "scheduled_shutdown" if age >= s["run_s"] else "")
            if reason:
                state, entered, event = "SHUTTING_DOWN", t, reason
                latch_after_shutdown = reason in {"operator_kill", "stale_heartbeat"}
        elif state == "SHUTTING_DOWN":
            ack = scenario not in {"hung_shutdown", "hung_boot"} and age >= s["shutdown_ack_s"]
            if ack:
                command = False
                state = "FAULT" if latch_after_shutdown else "COOLDOWN"
                entered, event = t, "clean_cut"
                next_request_s = (t // s["request_period_s"] + 1) * s["request_period_s"] + 1
            elif age >= s["shutdown_timeout_s"]:
                command, forced = False, True
                state, entered, event = "FAULT", t, "forced_shutdown_timeout"
        elif state == "COOLDOWN" and age >= s["cooldown_s"]:
            state, entered, event = "OFF", t, "cooldown_complete"
        # Plant update is separate from command. A welded switch cannot be made
        # safe by software. Detection assumes an independent power-good signal.
        physical = command or (physical and scenario == "switch_stuck_on")
        if physical and not command:
            state = "FAULT"
            if not mismatch_reported:
                event = "switch_power_mismatch"
                mismatch_reported = True
        p = config()["pi"]
        pi_w = (p["off_w"] if not physical else p["boot_w"] if state == "BOOTING"
                else p["shutdown_w"] if state == "SHUTTING_DOWN" else p["run_w"])
        rows.append({"time_s": t, "scenario": scenario, "state": state, "event": event,
                     "commanded_pi_power": command, "physical_pi_power": physical,
                     "pi_w": pi_w, "shutdown_ack": ack, "forced_cut": forced,
                     "esp32_on": True, "esp32_wifi_gnss_w": config()["loads"]["esp32_wifi_gnss_w"],
                     "motor_enable": state != "FAULT" and not killed and battery > s["low_battery_fraction"] and not latch_after_shutdown,
                     "battery_fraction_input": battery, "boot_attempts": attempts,
                     "failed_boots": failed_boots})
    return rows


def simulate_cpu(execution_scale=1.0, duration_s=None):
    """Preemptive EDF, one abstract execution lane, 1ms integer ticks.

    This is a workload feasibility calculation, not an ESP32 FreeRTOS/Wi-Fi
    implementation. No WCET, interrupts, two-core interference or cache model.
    """
    c = config()["cpu"]
    horizon = int((duration_s or c["horizon_s"]) * 1000)
    queue, jobs, busy = [], [], 0
    for tick in range(horizon):
        for task in c["tasks"]:
            if tick % task["period_ms"] == 0:
                job = {"task": task["name"], "release_ms": tick,
                       "deadline_ms": tick + task["deadline_ms"],
                       "remaining_ms": int(np.ceil(task["execution_ms"] * execution_scale)),
                       "completion_ms": None}
                jobs.append(job)
                heapq.heappush(queue, (job["deadline_ms"], len(jobs)-1))
        if queue:
            deadline, index = heapq.heappop(queue)
            job = jobs[index]
            job["remaining_ms"] -= 1
            busy += 1
            if job["remaining_ms"]:
                heapq.heappush(queue, (deadline, index))
            else:
                job["completion_ms"] = tick + 1
    eligible = [j for j in jobs if j["deadline_ms"] <= horizon]
    for job in jobs:
        job["missed_deadline"] = (job["deadline_ms"] <= horizon and
                                   (job["completion_ms"] is None or job["completion_ms"] > job["deadline_ms"]))
        job["response_ms"] = (None if job["completion_ms"] is None else
                               job["completion_ms"] - job["release_ms"])
    return {"execution_scale": execution_scale, "utilization": busy/horizon,
            "offered_utilization": sum(np.ceil(t["execution_ms"] * execution_scale) /
                                        t["period_ms"] for t in c["tasks"]),
            "deadline_misses": sum(j["missed_deadline"] for j in eligible),
            "eligible_jobs": len(eligible), "jobs": jobs}


def offload_latency_s(pi_ready, settings=None):
    c = settings or config()["cpu"]
    return (0 if pi_ready else config()["pi"]["boot_s"]) + c["offload_upload_s"] + c["offload_inference_s"] + c["offload_response_s"]


def _csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(output_dir: Path):
    """Execute all scenarios, saving full trace CSVs, JSON summary, and figures."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    c = config()
    (output_dir / "inputs.json").write_text(json.dumps(c, indent=2) + "\n")
    # 45 explicit irradiance/temperature/nameplate cases.
    pv_rows = [{"rating_w": rating, "poa_w_m2": poa, "cell_c": temp,
                "dc_w": float(panel_power(rating, poa, temp))}
               for rating in c["solar"]["panel_ratings_w"]
               for poa in c["solar"]["poa_irradiances_w_m2"]
               for temp in c["solar"]["cell_temperatures_c"]]
    _csv(output_dir / "pv_sweep.csv", pv_rows)
    dt = c["energy_step_s"]
    times = np.arange(0, c["runtime_horizon_h"] * 3600, dt)
    hour = (times / 3600 + c["solar"]["mission_start_clock_h"]) % 24
    # Artificial clear-day-like input, not weather or forest shading prediction.
    day_start, day_end = c["solar"]["daylight_start_h"], c["solar"]["daylight_end_h"]
    daylight = np.where((hour >= day_start) & (hour <= day_end),
                       np.sin(np.pi*(hour-day_start)/(day_end-day_start)), 0)
    ghi = c["solar"]["assumed_peak_ghi_w_m2"] * daylight
    # Use pvlib irradiance transposition with explicitly assumed sun geometry.
    zenith = np.where(daylight > 0, np.rad2deg(np.arccos(daylight)), 90)
    dni = np.where(daylight > c["solar"]["dni_min_daylight_fraction"], c["solar"]["dni_peak_fraction"] * c["solar"]["assumed_peak_ghi_w_m2"], 0)
    dhi = np.maximum(0, ghi - dni * np.cos(np.deg2rad(zenith)))
    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=c["solar"]["tilt_deg"], surface_azimuth=c["solar"]["panel_azimuth_deg"],
        solar_zenith=zenith, solar_azimuth=np.full_like(times, c["solar"]["solar_azimuth_deg"]),
        dni=dni, ghi=ghi, dhi=dhi, albedo=c["solar"]["albedo"])["poa_global"]
    _csv(output_dir / "assumed_solar_inputs.csv", [
        {"time_s": float(t), "clock_hour": float(h), "ghi_w_m2": float(g),
         "dni_w_m2": float(d), "dhi_w_m2": float(f), "zenith_deg": float(z),
         "poa_w_m2": float(p), "assumed_cell_c": c["solar"]["assumed_cell_c"]}
        for t, h, g, d, f, z, p in zip(times, hour, ghi, dni, dhi, zenith, poa)])
    solar_cases = [(0, "none")] + [(r, "synthetic_day") for r in c["solar"]["panel_ratings_w"]] + [(c["solar"]["constant_stress_panel_w"], "constant_100Wm2")]
    modes = list(zip(["esp32_only", "pi_always", "pi_10pct", "pi_25pct"], c["pi"]["duty_cases"]))
    energy_summary, traces = [], {}
    for mode, duty in modes:
        # Average 1s Pi states into battery steps to preserve 225s run periods.
        pi = pi_profile(np.arange(len(times)*dt), duty, c["pi"]["cycle_s"]).reshape(-1, dt).mean(axis=1)
        drive = np.where(times % c["loads"]["drive_cycle_s"] < c["loads"]["drive_cycle_s"]*c["loads"]["moving_fraction"],
                         c["loads"]["drive_moving_w"], c["loads"]["drive_idle_w"])
        load = drive + c["loads"]["esp32_wifi_gnss_w"] + c["loads"]["other_w"] + pi
        battery_cases = [(dict(c["battery"]), solar_cases)]
        for capacity in c["battery_sensitivity_nominal_wh"]:
            larger = dict(c["battery"], capacity_wh=capacity,
                          initial_wh=c["battery"]["initial_wh"] / c["battery"]["capacity_wh"] * capacity,
                          reserve_wh=c["battery"]["reserve_wh"] / c["battery"]["capacity_wh"] * capacity)
            battery_cases.append((larger, [(0, "none")]))
        for battery, applicable_solar in battery_cases:
            for rating, source in applicable_solar:
                irr = np.full_like(times, c["solar"]["constant_stress_poa_w_m2"]) if source == "constant_100Wm2" else poa
                temp = np.full_like(times, c["solar"]["assumed_cell_c"])
                solar = panel_power(rating, irr, temp) * c["solar"]["converter_efficiency"]
                rows = integrate_battery(load, solar, dt, **battery)
                key = f"{mode}_{rating}W_{source}_{battery['capacity_wh']:g}Wh"
                _csv(output_dir / f"energy_{key}.csv", rows)
                traces[key] = rows
                depletion = next((r["time_s"] / 3600 for r in rows if r["unserved_wh"] > 1e-9), None)
                energy_summary.append({"scenario": key, "mode": mode, "panel_w": rating,
                    "capacity_wh": battery["capacity_wh"],
                    "solar_input": source, "mean_pi_w": float(pi.mean()),
                    "mean_load_w": float(load.mean()), "solar_bus_wh": float(solar.sum()*dt/3600),
                    "reserve_reached_h": depletion, "final_soc": rows[-1]["soc_fraction"],
                    "load_wh": float(load.sum()*dt/3600),
                    "unserved_wh": sum(r["unserved_wh"] for r in rows),
                    "curtailed_wh": sum(r["curtailed_wh"] for r in rows),
                    "battery_loss_wh": sum(r["loss_wh"] for r in rows)})
    _csv(output_dir / "energy_scenarios.csv", energy_summary)
    # Idle/restart sensitivity distinguishes useful duty from powered fraction.
    sensitivity = []
    for cycle in c["pi"]["sensitivity_cycle_s"]:
        for duty in c["pi"]["duty_cases"][2:]:
            pi = pi_profile(np.arange(3600*c["pi"]["sensitivity_horizon_h"]), duty, cycle)
            sensitivity.append({"cycle_s": cycle, "useful_duty": duty,
                "mean_pi_w": float(pi.mean()), "powered_fraction": float(np.mean(pi > c["pi"]["off_w"])),
                "transitions_wh": (c["pi"]["boot_w"]*c["pi"]["boot_s"]+c["pi"]["shutdown_w"]*c["pi"]["shutdown_s"])*c["pi"]["sensitivity_horizon_h"]/cycle})
    _csv(output_dir / "pi_cycle_sensitivity.csv", sensitivity)
    supervisor_summary, supervisor_traces = [], {}
    for name in ["normal", "hung_boot", "hung_shutdown", "stale_heartbeat", "operator_kill", "low_battery", "switch_stuck_on"]:
        rows = simulate_supervisor(name, c["supervisor"]["duration_s"])
        supervisor_traces[name] = rows
        _csv(output_dir / f"supervisor_{name}.csv", rows)
        supervisor_summary.append({"scenario": name, "final_state": rows[-1]["state"],
            "boot_attempts": rows[-1]["boot_attempts"],
            "clean_cuts": sum(r["event"] == "clean_cut" for r in rows),
            "forced_cuts": sum(r["forced_cut"] for r in rows),
            "pi_wh": sum(r["pi_w"] for r in rows)/3600,
            "physical_power_at_end": rows[-1]["physical_pi_power"],
            "events": [{"time_s": r["time_s"], "event": r["event"]} for r in rows if r["event"]]})
    cpu_summary = []
    for scale in c["cpu"]["execution_scales"]:
        result = simulate_cpu(scale)
        _csv(output_dir / f"cpu_jobs_{scale}x.csv", result.pop("jobs"))
        cpu_summary.append(result)
    latency = [{"pi_initially_ready": ready, "assumed_latency_s": offload_latency_s(ready),
                "deadline_s": c["cpu"]["perception_deadline_s"],
                "meets_assumed_deadline": offload_latency_s(ready) <= c["cpu"]["perception_deadline_s"]}
               for ready in [True, False]]
    _csv(output_dir / "offload_latency.csv", latency)
    conservative = sleep_break_even_s(c["pi"]["run_w"], c["pi"]["off_w"], c["pi"]["boot_w"], c["pi"]["boot_s"], c["pi"]["shutdown_w"], c["pi"]["shutdown_s"])
    exact = ((c["pi"]["boot_w"]-c["pi"]["run_w"])*c["pi"]["boot_s"] + (c["pi"]["shutdown_w"]-c["pi"]["run_w"])*c["pi"]["shutdown_s"])/(c["pi"]["run_w"]-c["pi"]["off_w"])
    footprint = c["solar"]["mini_chassis_length_m"] * c["solar"]["mini_chassis_width_m"]
    area = [{"rating_w": rating,
             "required_stc_area_m2": rating/(1000*c["solar"]["assumed_stc_efficiency"]),
             "chassis_bounding_footprint_m2": footprint,
             "panel_to_footprint_ratio": rating/(1000*c["solar"]["assumed_stc_efficiency"]*footprint)}
            for rating in c["solar"]["panel_ratings_w"]]
    _csv(output_dir / "panel_area_feasibility.csv", area)
    summary = {"status": "assumption-driven software simulation; no hardware measurements",
               "pvlib_version": pvlib.__version__, "scenario_counts": {"pv_points":len(pv_rows), "battery":len(energy_summary), "pi_cycle":len(sensitivity), "supervisor":len(supervisor_summary), "cpu":len(cpu_summary), "offload":len(latency)},
               "sleep_break_even_conservative_off_s":conservative,
               "sleep_break_even_same_wall_time_off_s":max(0, exact),
               "battery": energy_summary, "supervisor": supervisor_summary,
               "panel_area": area,
               "reserve_esp32_only_ideal_hours": c["battery"]["reserve_wh"]*c["battery"]["discharge_efficiency"]/c["loads"]["esp32_wifi_gnss_w"],
               "cpu": cpu_summary, "offload": latency,
               "sources": ["https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.pvsystem.pvwatts_dc.html", "https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.irradiance.get_total_irradiance.html"]}
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    _figures(output_dir, traces, pv_rows, supervisor_traces, cpu_summary, sensitivity)
    return summary


def _figures(out, traces, pv_rows, supervisors, cpu, sensitivity):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 140, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for key, rows in traces.items():
        if "_0W_" in key and key.endswith("5.55Wh"):
            ax[0].plot([r["time_s"]/3600 for r in rows], [r["soc_fraction"]*100 for r in rows], label=key.split("_0W")[0])
        if key.startswith("pi_10pct") and key.endswith("5.55Wh"):
            ax[1].plot([r["time_s"]/3600 for r in rows], [r["soc_fraction"]*100 for r in rows], label=key.split("pi_10pct_")[1])
    for a in ax:
        a.set(xlabel="Elapsed time (h)", ylabel="Battery SOC (%)", ylim=(15, 95))
        a.axhline(20, color="black", ls=":", label="20% reserve")
        a.legend(fontsize=7)
        a.set_xlim(0, 2)
    ax[0].set_title("No solar: assumed compute policies")
    ax[1].set_title("10% useful Pi duty: assumed solar inputs")
    fig.suptitle("5.55 Wh nominal battery assumption, 50% moving duty, 08:00 start")
    fig.savefig(out / "battery_runtime.png"); plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for rating in [5, 10, 20]:
        for temp in [25, 60]:
            rows = [r for r in pv_rows if r["rating_w"] == rating and r["cell_c"] == temp]
            ax[0].plot([r["poa_w_m2"] for r in rows], [r["dc_w"] for r in rows], label=f"{rating} W, {temp}°C", ls="-" if temp==25 else "--")
    ax[0].set(xlabel="Assumed plane-of-array irradiance (W/m²)", ylabel="PVWatts DC output (W)", title="PVlib panel sweep")
    ax[0].legend(fontsize=7)
    for duty in [.1, .25]:
        rows = [r for r in sensitivity if r["useful_duty"] == duty]
        ax[1].plot([r["cycle_s"] for r in rows], [r["mean_pi_w"] for r in rows], marker="o", label=f"{duty:.0%} useful duty")
    ax[1].axhline(4, color="black", ls=":", label="always-on running")
    ax[1].set(xlabel="Start-to-start cycle (s)", ylabel="Mean Pi power (W)", title="Boot/shutdown energy included")
    ax[1].legend(fontsize=8)
    fig.savefig(out / "solar_and_pi_cycles.png"); plt.close(fig)
    states = ["OFF", "BOOTING", "RUNNING", "SHUTTING_DOWN", "COOLDOWN", "FAULT"]
    fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True, layout="constrained")
    for ax, name in zip(axes, ["normal", "hung_boot", "switch_stuck_on"]):
        rows = supervisors[name]
        t = [r["time_s"] for r in rows]
        ax.step(t, [states.index(r["state"]) for r in rows], where="post", label="supervisor state")
        ax.set_yticks(range(len(states)), states, fontsize=7)
        ax.set_title(name)
        right = ax.twinx()
        right.plot(t, [r["commanded_pi_power"] for r in rows], "--", color="tab:orange", label="switch command")
        right.plot(t, [r["physical_pi_power"] for r in rows], color="tab:red", alpha=.5, label="physical power")
        right.set(ylim=(-.1, 1.2), yticks=[0, 1], ylabel="Power state")
        if name == "switch_stuck_on": right.legend(loc="upper right", fontsize=7)
    axes[-1].set_xlabel("Elapsed time (s)")
    fig.suptitle("Software + assumed power-switch plant; no hardware validation")
    fig.savefig(out / "supervisor_states.png"); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
    ax.bar([str(r["execution_scale"])+"×" for r in cpu], [r["deadline_misses"] for r in cpu], color="#b35932")
    ax.set(xlabel="Scale on all assumed task execution times", ylabel="Missed job deadlines / 10 s", title="Single-lane preemptive EDF feasibility simulation")
    fig.savefig(out / "cpu_deadlines.png"); plt.close(fig)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/energy_compute"))
    print(json.dumps(run(parser.parse_args().output), indent=2))
