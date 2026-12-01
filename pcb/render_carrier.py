"""Readable raster projection of native pcbnew-exported routing geometry."""
from pathlib import Path
import csv
import json
import os
import tempfile
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "crawler-matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle

base = Path(__file__).resolve().parent
fig, ax = plt.subplots(figsize=(16.5, 10), constrained_layout=True)
ax.add_patch(Rectangle((10, 10), 165, 100, facecolor="#f4f7f4", edgecolor="#163d30", linewidth=2))
for item in json.loads((base / "route-geometry.json").read_text()):
    a, b = item["start"], item["end"]
    if item["via"]:
        ax.add_patch(Circle(a, .4, facecolor="#bd9b4c", edgecolor="#666", linewidth=.4))
    else:
        ax.plot([a[0], b[0]], [a[1], b[1]], color="#bd452d" if item["layer"] == "F.Cu" else "#346c9d", linewidth=item["width_mm"]*2, alpha=.8)
seen = set()
for pin in csv.DictReader((base / "pin-net-map.csv").open()):
    x, y = float(pin["x_mm"]), float(pin["y_mm"])
    ax.add_patch(Circle((x, y), .85, facecolor="#cba854", edgecolor="#393e3a", linewidth=.5))
    ax.add_patch(Circle((x, y), .45, facecolor="#fff"))
    if pin["reference"] not in seen:
        seen.add(pin["reference"])
        ax.text(x, y-2.5, pin["reference"], fontsize=9, ha="center")
    if pin["reference"] == "J1" and pin["net"] != "NC":
        ax.text(11.5, y+.5, pin["pin"], fontsize=7)
for item in csv.DictReader((base / "pin-net-map.csv").open()):
    if item["reference"] == "J1" and item["net"] not in ("NC", "GND"):
        ax.text(80, float(item["y_mm"])-.5, item["net"], fontsize=7, color="#182d3f", bbox={"facecolor": "white", "edgecolor": "none", "alpha": .75, "pad": .1})
ax.text(92, 14, "CRAWLER V1 · 3.3 V CONNECTOR CARRIER", fontsize=13, ha="center", weight="bold")
ax.text(92, 89, "Power conversion, Pi latch/isolation and motor interlocks are external", fontsize=10, ha="center")
ax.text(92, 92, "GPIO41 = SCL · USB debug · no motor / servo / Pi load current", fontsize=10, ha="center")
ax.text(92, 107, "J2 GNSS    J3 safe PWM    J4 Pi module    J5 interlock    J6 monitor    R1–R3 pulldowns", fontsize=9, ha="center")
ax.set(xlim=(7, 178), ylim=(113, 7), aspect="equal", xlabel="mm", ylabel="mm")
ax.set_title("Native KiCad route geometry · red F.Cu / blue B.Cu · integration prototype")
fig.savefig(base / "carrier-routed.png", dpi=150)
plt.close(fig)
