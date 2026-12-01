"""Real ngspice transient sweeps of declared behavioral equivalents.

No model here is a TI transistor/switching model or measured crawler load.
"""
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import numpy as np
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "crawler-matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "crawler-cache"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]


def simulate(name, body, vectors, output_dir, stop=.1, step=1e-5):
    exe = shutil.which("ngspice")
    if not exe:
        raise RuntimeError("ngspice is required; no numerical fallback is used")
    output_dir.mkdir(parents=True, exist_ok=True)
    deck = f"Crawler behavioral experiment: {name}\n" + body + f"""
.control
set wr_singlescale
set wr_vecnames
tran {step} {stop}
wrdata {name}.dat {' '.join(vectors)}
quit
.endc
.end
"""
    (output_dir / f"{name}.cir").write_text(deck)
    proc = subprocess.run([exe, "-b", f"{name}.cir"], cwd=output_dir, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (output_dir / f"{name}.log").write_text(proc.stdout)
    if proc.returncode or not (output_dir / f"{name}.dat").exists():
        raise RuntimeError(f"ngspice failed in {name}: {proc.stdout[-2000:]}")
    data = np.loadtxt(output_dir / f"{name}.dat", skiprows=1)
    if not np.isfinite(data).all():
        raise RuntimeError(f"Nonfinite trace in {name}")
    return data


def run(output_dir: Path):
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {"model": "behavioral equivalents; not vendor-validated switchers",
              "assumed_pack_v": [6.0, 8.4], "rails": {}, "inrush": {}}
    plots = {}
    for name in ("shared", "separate"):
        body = (ROOT / "circuits" / f"rails_{name}.cir").read_text()
        data = simulate(f"rails_{name}", body, ["v(logic)", "v(rail5)", "v(battery)"], output_dir)
        report["rails"][name] = {"logic_min_v": float(data[:, 1].min()),
                                 "compute_min_v": float(data[:, 2].min()),
                                 "battery_min_v": float(data[:, 3].min())}
        plots[f"rails_{name}"] = data
    for name, slew, capacitance in (("fast_large", .001, .0068),
                                    ("slow_large", .020, .0068),
                                    ("slow_small", .020, .001)):
        body = (ROOT / "circuits" / "inrush.cir").read_text().replace("{SLEW_END}", str(.01 + slew)).replace("{BULK_C}", str(capacitance))
        data = simulate(f"inrush_{name}", body, ["v(pi)", "i(vsense)"], output_dir)
        report["inrush"][name] = {"slew_s": slew, "bulk_f": capacitance,
                                  "peak_a": float(data[:, 2].max()), "final_pi_v": float(data[-1, 1])}
        plots[f"inrush_{name}"] = data
    data = simulate("undervoltage", (ROOT / "circuits" / "undervoltage.cir").read_text(),
                    ["v(battery)", "v(logic)", "v(inhibit)"], output_dir)
    report["undervoltage"] = {
        "inhibit_time_s": float(data[data[:, 3] > 3, 0][0]),
        "logic_below_3v_time_s": float(data[data[:, 2] < 3, 0][0]),
        "assumed_inhibit_threshold_v": 6.2}
    plots["undervoltage"] = data
    data = simulate("interlocks", (ROOT / "circuits" / "interlocks.cir").read_text(),
                    ["v(motor_permit)", "v(pi_latch)", "v(esp_ok)", "v(kill_ok)"], output_dir, stop=.06)
    reset = (data[:, 0] > .021) & (data[:, 0] < .029)
    report["interlocks"] = {"pi_retained_during_reset": bool(np.min(data[reset, 2]) > 3),
                             "motor_inhibited_during_reset": bool(np.max(data[reset, 1]) < .1)}
    plots["interlocks"] = data
    watchdog_body = (ROOT / "circuits" / "interlocks.cir").read_text().replace(
        "Vkill kill_ok 0 PWL(0 3.3 0.032 3.3 0.032001 0 0.06 0)", "Vkill kill_ok 0 3.3")
    watchdog = simulate("watchdog_only", watchdog_body, ["v(motor_permit)", "v(pi_latch)"], output_dir, stop=.06)
    after_timeout = (watchdog[:, 0] > .039) & (watchdog[:, 0] < .040)
    report["interlocks"]["watchdog_independently_inhibits"] = bool(np.max(watchdog[after_timeout, 1]) < .1)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    for name in ("shared", "separate"):
        d = plots[f"rails_{name}"]
        axes[0, 0].plot(d[:, 0]*1000, d[:, 1], label=f"{name} logic")
    axes[0, 0].axhline(3, color="red", linestyle="--", label="3.0 V criterion")
    axes[0, 0].set(title="Assumed 8 A disturbance: rail partition", ylabel="V")
    for name in report["inrush"]:
        d = plots[f"inrush_{name}"]
        axes[0, 1].plot(d[:, 0]*1000, d[:, 2], label=name)
    axes[0, 1].set(title="Pi equivalent: ramp slew and bulk C", ylabel="A")
    d = plots["undervoltage"]
    for i, label in enumerate(("battery", "logic", "inhibit"), 1):
        axes[1, 0].plot(d[:, 0]*1000, d[:, i], label=label)
    axes[1, 0].set(title="Assumed comparator threshold 6.2 V", ylabel="V")
    d = plots["interlocks"]
    for i, label in enumerate(("motor permit", "Pi latch", "ESP healthy", "kill healthy"), 1):
        axes[1, 1].plot(d[:, 0]*1000, d[:, i], label=label)
    axes[1, 1].set(title="Reset inhibits motor; Pi latch holds", ylabel="V")
    for ax in axes.flat:
        ax.set_xlabel("time (ms)")
        ax.grid(alpha=.2)
        ax.legend(fontsize=8)
    fig.suptitle("ngspice behavioral assumptions — not measured hardware")
    fig.savefig(output_dir / "electrical-transients.png", dpi=160)
    fig.savefig(output_dir / "electrical-transients.svg")
    plt.close(fig)
    version = subprocess.run([shutil.which("ngspice"), "--version"], text=True, capture_output=True)
    (output_dir / "versions.txt").write_text(version.stdout + version.stderr)
    (output_dir / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps(run(ROOT / "results" / "electrical"), indent=2))
