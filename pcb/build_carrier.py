"""Generate an intentionally spacious connector carrier using KiCad pcbnew.

Run with KiCad's bundled Python, not the experiment virtualenv. Protection,
power conversion, Pi signal isolation, and AON latch are OFF-BOARD contracts.
"""
from pathlib import Path
import csv
import json
import xml.etree.ElementTree as ET
import pcbnew as k

OUT = Path(__file__).resolve().parent
board = k.BOARD()
mm = k.FromMM
P = lambda x, y: k.VECTOR2I(mm(x), mm(y))
nets = {}
rows = {}
pin_rows = []
allpoints = {}
placed_vias = set()
library = OUT / "CrawlerLab.pretty"
library.mkdir(exist_ok=True)

ctrl = ["3V3_AON", "GND", "GNSS_TX_TO_ESP", "ESP_TX_TO_GNSS", "GNSS_PPS",
        "ESC_PWM_RAW", "STEER_PWM_RAW", "ACTUATOR_PERMIT_REQ", "PI_PWR_ON_REQ",
        "PI_SHUTDOWN_REQ_N", "PI_OFF_COMPLETE", "PI_APP_HEARTBEAT", "PI_5V_GOOD",
        "ESP_TX_TO_PI", "PI_TX_TO_ESP", "ESP_WATCHDOG_TICK", "MOTOR_KILL_LATCHED_N",
        "POWER_I2C_SDA", "POWER_I2C_SCL", "POWER_FAULT_N", "PI_PWR_OFF_REQ", "GND", "", "GND"]
gpio = ["3V3", "GND", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "21", "41", "39", "40", "GND", "NC", "GND"]
for i, name in enumerate(ctrl):
    if name and name not in nets:
        net = k.NETINFO_ITEM(board, name)
        board.Add(net)
        nets[name] = net
        rows[name] = 20 + i*2.54
for i, name in enumerate(("ESC_PWM_SAFE", "STEER_PWM_SAFE")):
    net = k.NETINFO_ITEM(board, name)
    board.Add(net)
    nets[name] = net
    rows[name] = 82 + i*2.54


def text(value, x, y, size=1, layer=k.F_SilkS):
    item = k.PCB_TEXT(board)
    item.SetText(value)
    item.SetPosition(P(x, y))
    item.SetTextSize(P(size, size))
    item.SetTextThickness(mm(.15))
    item.SetLayer(layer)
    board.Add(item)


def track(net, a, b, layer, width=.35):
    if a == b:
        return
    item = k.PCB_TRACK(board)
    item.SetStart(P(*a))
    item.SetEnd(P(*b))
    item.SetWidth(mm(width))
    item.SetLayer(layer)
    item.SetNet(nets[net])
    board.Add(item)


def via(net, x, y):
    key = (net, x, y)
    if key in placed_vias:
        return
    placed_vias.add(key)
    item = k.PCB_VIA(board)
    item.SetPosition(P(x, y))
    item.SetWidth(mm(.8))
    item.SetDrill(mm(.4))
    item.SetViaType(k.VIATYPE_THROUGH)
    item.SetLayerPair(k.F_Cu, k.B_Cu)
    item.SetNet(nets[net])
    board.Add(item)


def connector(ref, value, names, x, y, vertical=False):
    footprint = k.FOOTPRINT(board)
    footprint.SetReference(ref)
    footprint.SetValue(value)
    footprint.SetFPID(k.LIB_ID("CrawlerLab", f"Header_1x{len(names)}_P2.54"))
    footprint.SetPosition(P(x, y))
    footprint.Reference().SetPosition(P(x, y-3))
    footprint.Reference().SetTextSize(P(1, 1))
    footprint.Reference().SetTextThickness(mm(.15))
    footprint.Value().SetVisible(False)
    for index, name in enumerate(names):
        px, py = (x, y+2.54*index) if vertical else (x+2.54*index, y)
        pad = k.PAD(footprint)
        pad.SetNumber(str(index+1))
        pad.SetAttribute(k.PAD_ATTRIB_PTH)
        pad.SetShape(k.PAD_SHAPE_RECT if index == 0 else k.PAD_SHAPE_CIRCLE)
        pad.SetSize(P(1.7, 1.7))
        pad.SetDrillSize(P(1, 1))
        layers = k.LSET.AllCuMask()
        layers.AddLayer(k.F_Mask); layers.AddLayer(k.B_Mask)
        pad.SetLayerSet(layers)
        pad.SetPosition(P(px, py))
        if name:
            pad.SetNet(nets[name])
            allpoints.setdefault(name, []).append((px, py, ref, index+1))
        footprint.Add(pad)
        pin_rows.append({"reference": ref, "pin": index+1, "net": name or "NC",
                         "x_mm": px, "y_mm": py, "esp_gpio_if_J1": gpio[index] if ref == "J1" else ""})
    board.Add(footprint)
    k.PCB_IO_MGR.FindPlugin(k.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(library), footprint)
    return footprint


connector("J1", "ESP32_CABLE_24", ctrl, 20, 20, True)
groups = [
    ("J2", "GNSS_MODULE", [ctrl[i-1] for i in (1, 2, 3, 4, 5)]),
    ("J3", "ESC_SERVO_SIGNALS", ["ESC_PWM_SAFE", "STEER_PWM_SAFE", "GND"]),
    ("J4", "EXT_PI_LATCH_ISOLATOR", [ctrl[i-1] for i in (22, 9, 21, 10, 11, 12, 13, 14, 15)]),
    ("J5", "EXT_MOTOR_INTERLOCK", [ctrl[i-1] for i in (1, 24, 6, 7, 8, 16, 17)] + ["ESC_PWM_SAFE", "STEER_PWM_SAFE"]),
    ("J6", "POWER_MONITOR", [ctrl[i-1] for i in (24, 18, 19, 20)]),
]
xpos = 35
for ref, value, names in groups:
    connector(ref, value, names, xpos, 98)
    text({"J2": "GNSS", "J3": "PWM OUT", "J4": "PI MODULE", "J5": "INTERLOCK", "J6": "MONITOR"}[ref], xpos+2.54*(len(names)-1)/2, 104, .8)
    xpos += 2.54*len(names)+4

# Passive pull-downs are on this carrier. Active gates/latch remain external.
for ref, net, xpos in (("R1", "ACTUATOR_PERMIT_REQ", 147), ("R2", "PI_PWR_ON_REQ", 155), ("R3", "PI_PWR_OFF_REQ", 163)):
    connector(ref, "100k_PULLDOWN", [net, "GND"], xpos, 98)
    text("100k", xpos+1.27, 104, .8)

for net, points in allpoints.items():
    ybus = rows[net]
    xs = [p[0] for p in points if p[2] != "J1"]
    # Every branch has its own x column; B.Cu crosses F.Cu buses without joining.
    for x, y, ref, pin in points:
        if ref == "J1":
            if abs(y-ybus) < .01:
                continue
            # Duplicate GND contacts: short F.Cu stub to separate B.Cu column.
            track(net, (x, y), (24, y), k.F_Cu)
            via(net, 24, y)
            track(net, (24, y), (24, ybus), k.B_Cu)
            via(net, 24, ybus)
            xs.append(24)
        else:
            track(net, (x, y), (x, ybus), k.B_Cu)
            via(net, x, ybus)
    start = 20 if net in ctrl else min(xs)
    track(net, (start, ybus), (max(xs), ybus), k.F_Cu, .5 if net in ("GND", "3V3_AON") else .35)

for a, b in [((10, 10), (175, 10)), ((175, 10), (175, 110)), ((175, 110), (10, 110)), ((10, 110), (10, 10))]:
    edge = k.PCB_SHAPE(board)
    edge.SetShape(k.SHAPE_T_SEGMENT)
    edge.SetStart(P(*a)); edge.SetEnd(P(*b)); edge.SetLayer(k.Edge_Cuts); edge.SetWidth(mm(.05))
    board.Add(edge)
text("CRAWLER V1 / CONNECTOR CARRIER / 3.3V LOGIC ONLY", 94, 14, 1.1)
text("NO MOTOR, SERVO OR PI LOAD CURRENT / ALL POWER SWITCHING OFFBOARD", 94, 17, .9)
text("GPIO41=SCL / USB DEBUG / J5 EXTERNAL HARDWARE INTERLOCK REQUIRED", 95, 89, .9)
text("J4: Pi AON latch must survive ESP reset; isolate every off-domain signal", 95, 92, .85)
for name, row in rows.items():
    text(name, 92, row-.8, .65, k.F_Fab)
board.SetCopperLayerCount(2)
k.SaveBoard(str(OUT / "crawler-carrier.kicad_pcb"), board)
with (OUT / "pin-net-map.csv").open("w") as handle:
    writer = csv.DictWriter(handle, fieldnames=pin_rows[0].keys())
    writer.writeheader(); writer.writerows(pin_rows)

root = ET.Element("export", version="D")
components = ET.SubElement(root, "components")
for footprint in board.GetFootprints():
    comp = ET.SubElement(components, "comp", ref=footprint.GetReference())
    ET.SubElement(comp, "value").text = footprint.GetValue()
netroot = ET.SubElement(root, "nets")
for name, points in allpoints.items():
    net = ET.SubElement(netroot, "net", code=str(nets[name].GetNetCode()), name=name)
    for x, y, ref, pin in points:
        ET.SubElement(net, "node", ref=ref, pin=str(pin))
ET.indent(root)
ET.ElementTree(root).write(OUT / "carrier.net", encoding="utf-8", xml_declaration=True)
(OUT / "generation.json").write_text(json.dumps({"kicad": k.Version(), "footprints": len(list(board.GetFootprints())), "nets": len(nets), "tracks_and_vias": len(list(board.GetTracks())), "power_components_on_board": False}, indent=2)+"\n")
geometry = []
for item in board.GetTracks():
    geometry.append({"start": [k.ToMM(item.GetStart().x), k.ToMM(item.GetStart().y)],
                     "end": [k.ToMM(item.GetEnd().x), k.ToMM(item.GetEnd().y)],
                     "width_mm": k.ToMM(item.GetWidth(k.F_Cu) if isinstance(item, k.PCB_VIA) else item.GetWidth()), "layer": item.GetLayerName(),
                     "net": item.GetNetname(), "via": isinstance(item, k.PCB_VIA)})
(OUT / "route-geometry.json").write_text(json.dumps(geometry, indent=2)+"\n")
(OUT / "fp-lib-table").write_text('(fp_lib_table (lib (name "CrawlerLab")(type "KiCad")(uri "${KIPRJMOD}/CrawlerLab.pretty")(options "")(descr "Generated carrier connector footprints")))\n')
print("Saved native KiCad carrier, pin map, and connectivity netlist")
