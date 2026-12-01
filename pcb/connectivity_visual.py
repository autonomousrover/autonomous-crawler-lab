"""Draw an SVG connector schematic from the actual PCB-generated pin map."""
from pathlib import Path
import csv
from collections import defaultdict
from html import escape

base = Path(__file__).resolve().parent
groups = defaultdict(list)
for row in csv.DictReader((base / "pin-net-map.csv").open()):
    groups[row["reference"]].append(row)
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="1110" viewBox="0 0 1400 1110">',
       '<rect width="1400" height="1110" fill="#f8fafc"/>',
       '<style>text{font-family:monospace;fill:#142b42} .title{font-family:sans-serif;font-weight:700} .small{font-size:13px} .pin{font-size:14px}</style>']


def label(x, y, content, css="pin"):
    svg.append(f'<text x="{x}" y="{y}" class="{css}">{escape(content)}</text>')


label(36, 42, "Crawler V1 connector schematic / identical net labels are connected", "title")
label(36, 66, "Generated from pin-net-map.csv. 3.3V logic only. Switching power and protection modules remain off board.", "small")
label(36, 91, "No raw GNSS RF layout; no motor/servo/Pi load current crosses this board.", "small")


def group(ref, title, x, y, width=380):
    pins = groups[ref]
    height = 54 + len(pins)*25
    svg.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="5" fill="white" stroke="#466986" stroke-width="2"/>')
    label(x+14, y+26, f"{ref}: {title}", "title")
    for i, row in enumerate(pins):
        py = y+53+i*25
        svg.append(f'<line x1="{x+8}" y1="{py-5}" x2="{x+34}" y2="{py-5}" stroke="#17808d" stroke-width="2"/>')
        suffix = f' [ESP GPIO{row["esp_gpio_if_J1"]}]' if row["esp_gpio_if_J1"] not in ("", "3V3", "GND", "NC") else ""
        label(x+42, py, f'{row["pin"]:>2}  {row["net"]}{suffix}')


group("J1", "off-board ESP32 controller", 35, 125, 510)
group("J2", "UART GNSS module", 580, 125, 370)
group("J3", "safe PWM signals only", 985, 125, 380)
group("J4", "external Pi latch + isolation", 580, 330, 410)
group("J5", "external motor interlock", 1015, 330, 350)
group("J6", "external power monitor", 580, 650, 410)
for i, ref in enumerate(("R1", "R2", "R3")):
    group(ref, "100k pulldown", 35+i*450, 850, 420)
label(36, 1025, "J5 external contract: watchdog + manual stop clear latched motor permit; PWM buffers default disabled.", "small")
label(36, 1050, "J4 external contract: AON Pi latch retains state during ESP reset; Pi UART/GPIO interfaces isolated while unpowered.", "small")
label(36, 1075, "R1 forces permit request low during ESP reset. R2/R3 prevent false Pi latch commands. Modules are not yet validated.", "small")
svg.append("</svg>")
(base / "connector-schematic.svg").write_text("\n".join(svg))
