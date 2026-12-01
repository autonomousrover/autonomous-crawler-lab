# Electrical transients and connector carrier

Executed 2026-11-30 with ngspice 47 and KiCad 10.0.8. All circuit loads, source impedances, thresholds, and component equivalents below are assumptions. The starting pack envelope is **2S, 6.0–8.4 V**, not a selected battery or approved discharge policy. These experiments identify dependencies and failure cases; they do not certify a vehicle or validate a regulator design.

## What ran and what it means

`experiments.electrical.run(output_dir: Path)` calls the installed **ngspice executable**, writes exact expanded decks and console logs, reads its time-domain traces, and returns a JSON-serializable summary. It has no numerical fallback. Six integration tests exercised eight ngspice runs. Each case preserves `.cir`, `.log`, and header-bearing ASCII `.dat` traces. `results/electrical/summary.json`, `versions.txt`, and PNG/SVG figures preserve the recorded run.

| Case | Deliberately declared equivalent | Observed result |
| --- | --- | --- |
| Poor shared rail | 7.4 V pack, 80 mΩ pack impedance, 0.5→8.5 A input disturbance; 5.1 V equivalent with 240 mΩ output path and 470 µF; an additional 8 A disturbance referred to the shared 5 V rail; 3.3 V LDO equivalent with 0.4 V dropout | Logic minimum **2.708 V**; shared compute supply **3.108 V**; pack **6.720 V** |
| Separate regulators | Same imposed pack disturbance; separate 5.1/3.3 V equivalents with 50 mΩ output paths; compute 1 A, logic 0.3 A | Logic minimum **3.285 V**, compute **5.050 V**, pack **6.720 V** |
| Pi inrush: fast / large | 0→5.1 V ramp in 1 ms; 6,800 µF; 80 mΩ path; 10.2 Ω load | Peak **29.285 A** |
| Pi inrush: slow / large | 20 ms ramp, other parameters unchanged | Peak **2.203 A** |
| Pi inrush: slow / small | 20 ms ramp; 1,000 µF | Peak **0.747 A** |
| Undervoltage | Pack ramps 7.4→3.0 V; ideal 6.2 V comparator; ideal 3.3 V regulator with 0.5 V dropout | Inhibit asserts at **36.365 ms**, logic crosses below 3 V at **73.185 ms** |
| Reset and operator stop | Explicit waveform-driven request, ESP health, stop and watchdog; AND-equivalent motor gate | Motor permit defaults low, drops during ESP reset and after operator kill |
| Independent watchdog | Repeat without operator kill | Watchdog failure independently drops motor permit |

Both interlock cases separately hold Pi power-latch state through ESP reset, then clear it on an explicit off request. The actual ngspice state-memory equivalent is a charged capacitor with controlled switches and leakage, **not** a validated latch implementation. The comparator has no delay/hysteresis, and the watchdog-health input is a stimulus rather than a simulated TPS3431 timer. These distinctions are intentional and visible in the decks.

The shared-rail case is a constructed bad example. Its pack current and output-referred disturbance are independently imposed; the ideal behavioral regulator is not an energy-conserving switching converter. Do not derive battery power, efficiency, thermal rating, conducted EMI, or a real motor model from those currents. The comparison illustrates coupling through assumed impedance and dropout, not a universal guarantee for all shared or separate supplies. The separate-rail case can also fail when pack sag exceeds regulator headroom.

The 29 A inrush result deliberately excludes current limiting, switch thermal limits, and supply foldback; it is **not** a predicted Pi current or acceptable design. It shows why both capacitance and ramp timing matter before selecting current limiting. All three cases settle at 5.060 V under the equivalent resistor load. A real Pi is not a constant resistor, and its boot workload must be measured. Likewise, the modeled 6.2 V threshold is not a recommended lithium-cell cutoff. No battery charger, BMS, solar controller, reverse-polarity network, fuse, or transient suppressor was validated here.

## Native PCB deliverable

[`pcb/crawler-carrier.kicad_pcb`](../pcb/crawler-carrier.kicad_pcb) is a native KiCad two-layer **165 × 100 mm connector interconnect carrier**, generated with `pcbnew`, containing nine footprints, 23 nets, and 102 tracks/vias. The generous rectangular matrix layout is intended for reviewing connectivity, not compact mechanical packaging. It contains six headers and three 100 kΩ pull-down positions. Every intended copper connection is routed. **J1 pin 23 is an intentional unassigned spare.**

An actual KiCad CLI DRC run reported **0 violations and 0 unconnected pads**. The full [`drc-report.txt`](../pcb/drc-report.txt) is preserved, including KiCad's default ignored-check list. No schematic ERC or schematic-to-board parity check was run: the deliverable includes a netlist-generated **SVG connector schematic**, not an editable KiCad schematic. DRC success does not approve the external module circuits, connectors, resistor packages, current capacity, environmental protection, or manufacturing readiness.

The connector footprints are generated and embedded, with a matching local `CrawlerLab.pretty` library and `fp-lib-table`. They are generic 2.54 mm prototyping geometries, not verified manufacturer part footprints or a keyed production connector selection. R1–R3 use generic two-hole positions rather than a selected resistor body. Connector mating orientation, strain relief, actual resistor package, courtyards, mounting holes, mechanical clearance, test points, enclosure, ESD, trace/current/temperature limits, and purchased-part verification remain open. **This is not fabrication ready.**

| Interface | Implemented copper connectivity / external contract |
| --- | --- |
| J1 | 24-position cable to an off-board ESP32; detailed pin/net/GPIO mapping in `pin-net-map.csv` |
| J2 | 3.3 V reference/small-load supply, ground, crossed UART and optional GNSS PPS to a receiver module |
| J3 | Hardware-gated `ESC_PWM_SAFE`, `STEER_PWM_SAFE`, and logic ground only; servo and motor power remain off board |
| J4 | On/off latch requests, shutdown request, poweroff completion, heartbeat, 5 V good and UART to an **external Pi power-latch/isolation module** |
| J5 | Raw PWM, permit request, watchdog tick and kill status to an **external independent motor interlock**; safe PWM returns to J3 |
| J6 | I2C/fault and logic ground to an external protected-power/current-monitor module |
| R1 | Physical pull-down on actuator-permit request: ESP GPIO reset/high impedance removes the request |
| R2 / R3 | Physical pull-downs on Pi power-on and power-off request inputs: prevent floating latch commands |

**External J5 module requirement:** independent watchdog timeout and physical latching stop must clear motor permission; missing request must disable the PWM buffer; manual rearm is required. The independent physical stop must interrupt a suitably rated motor-energy path outside this board. Restoring Wi-Fi or rebooting either CPU must not restart motion. The external module has **not** been designed or validated, so the passive carrier alone provides no complete stop function. The ESC's actual signal-loss and braking behavior is also unresolved.

**External J4 module requirement:** its Pi power latch is powered from an always-on supply and retains state through ESP reset. Off requests or defined hardware protection clear it. Pi-side UART/GPIO buffers must be safe when either domain is unpowered, and the switched Pi supply must be independently measured. All Pi 5 V load current bypasses this carrier. This separates an ESP reset from a Pi hard power cycle; a direct MCU enable-to-switch wire would cut power during reset and defeat the distinction. The carrier wires this contract; it does not implement the latch or isolation.

The native board and CSV use **GPIO41 for I2C SCL**, reserving GPIO38 because the selected DevKitC-1 v1.1 direction uses it for an RGB LED. GPIO39/40/41 are consequently unavailable for pad JTAG in this allocation; USB/service UART are the intended debug interfaces. Confirm the exact board revision and cable map before assembly. This supersedes the earlier GPIO38 proposal.

There is no raw GNSS RF layout on this board. J2 is a module connector: antenna ground plane, keepout, RF trace, bias, lightning/ESD and cable requirements belong to the selected receiver/antenna assembly. Keep that module away from motor wiring, regulator inductors and Wi-Fi antennas according to its manufacturer requirements. Do not treat the PCB's open matrix area as a validated antenna keepout.

## Artifacts and reproduction

- [`electrical-transients.png`](../results/electrical/electrical-transients.png) and SVG: simulated transient comparisons.
- [`carrier-routed.png`](../pcb/carrier-routed.png): readable projection of native KiCad route geometry; red front copper, blue back copper.
- [`carrier-routed.svg`](../pcb/carrier-routed.svg): actual KiCad CLI multilayer export.
- [`connector-schematic.svg`](../pcb/connector-schematic.svg): connector schematic generated from the exact PCB pin map; identical net labels connect.
- [`carrier.net`](../pcb/carrier.net), [`pin-net-map.csv`](../pcb/pin-net-map.csv), and [`route-geometry.json`](../pcb/route-geometry.json): machine-readable connectivity and geometry.
- [`carrier.step`](../pcb/carrier.step): real KiCad/Open CASCADE STEP export with board/copper; **no assembled connector/module 3D models**.
- `tool-version.txt`, `generation.json`, `export-*.log`, `drc-cli-help.txt`: actual tool/version/export records.

From repository root:

```sh
.venv/bin/python -m pytest tests/test_electrical.py -q
.venv/bin/python -m experiments.electrical

# On this Mac, using the already installed official KiCad app copy:
export KICAD_CONFIG_HOME=/private/tmp/crawler-kicad-config
.tools/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 pcb/build_carrier.py
.venv/bin/python pcb/connectivity_visual.py
.venv/bin/python pcb/render_carrier.py
.tools/KiCad.app/Contents/MacOS/kicad-cli pcb drc -o pcb/drc-report.txt pcb/crawler-carrier.kicad_pcb
.tools/KiCad.app/Contents/MacOS/kicad-cli pcb export svg -l F.Cu,B.Cu,F.Silkscreen,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet -o pcb/carrier-routed.svg pcb/crawler-carrier.kicad_pcb
.tools/KiCad.app/Contents/MacOS/kicad-cli pcb export step --board-only --include-tracks --include-pads -f -o pcb/carrier.step pcb/crawler-carrier.kicad_pcb
```

The local `.tools` app is an execution environment, not a checked-in dependency. On other systems, use the installed KiCad CLI and a Python interpreter with matching `pcbnew` bindings. The experiment virtualenv is distinct from KiCad's bundled Python. The board generator and export helpers create artifacts; they do not implement vehicle firmware.

## Evidence sources

The companion research record `autonomous-crawler-docs/docs/research/004-power-controls-sources.md` contains the broader power architecture and reviewed manufacturer/distributor links. Direct primary references behind the design constraints are:

- [Espressif ESP32-S3 electrical/boot/peripheral datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) and [hardware checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html): logic supply, startup and pin reservations. The 3.0 V experiment criterion follows the recommended operating range; it is not a modeled brownout-detector threshold.
- [Espressif DevKitC-1 v1.1 guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html): selected-board pin availability, including the GPIO38 RGB LED. Root engineering research identified this module-board conflict; this PCB allocation reserves that pin.
- [Raspberry Pi supply recommendations](https://www.raspberrypi.com/documentation/computers/getting-started.html#power-supply): Zero models 5 V/2.5 A, Pi 4B 5 V/3 A; these capacities do not specify actual mission consumption.
- [Raspberry Pi official overlay reference](https://raw.githubusercontent.com/raspberrypi/firmware/master/boot/overlays/README): shutdown request and poweroff-complete semantics; `gpio-poweroff` changes halt/reboot behavior and requires external power switching.
- [TI TPS22990](https://www.ti.com/product/TPS22990), [TPS25947](https://www.ti.com/lit/ds/symlink/tps25947.pdf), [TPS3431](https://www.ti.com/product/TPS3431), [SN74LVC2G125](https://www.ti.com/product/SN74LVC2G125): candidate switch, protected eFuse, independent watchdog and off-domain buffer functions. **No vendor SPICE models were used.**
- [ngspice project documentation](https://ngspice.sourceforge.io/docs.html): simulator documentation; the actual invoked version is preserved in `results/electrical/versions.txt`.
- Installed official KiCad CLI `version`, `pcb drc --help`, export output and native board parsing provide the tool evidence recorded beside the PCB artifacts.

Next useful evidence is physical bench measurement: rails at startup/stall/radio peaks, fault/kill behavior with disconnected CPUs, Pi rail discharge and cable backfeed, power-latch reset retention, and thermal behavior at low pack voltage. None of those bench tests has been performed.
