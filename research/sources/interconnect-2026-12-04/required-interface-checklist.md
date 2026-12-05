# Complete-rover interface requirements for the sourcing study

This is a review checklist assembled from the current recorded architecture, not a new schematic or a claim of electrical qualification. Custom circuit pin numbers, connector choices, wire lengths and ratings remain dependent layout work. It is intentionally separate from the BOM so that deleting a BOM item cannot also erase the requirement to supply it.

| Required assembly/function | Interfaces that must be accounted for | Current evidence boundary |
|---|---|---|
| P126 panel | Factory M3511 lead, mating inlet/adapter, polarity, PV input disconnect/protection, cable retention | Manufacturer plug reference and drawing; actual mating/sealing not checked |
| One shared2S pack | Main power mate, adjacent main protection/disconnect, retention, two cell groups and midpoint access | Reference battery connector family and actual limits unresolved; selected replacement requires its exact interfaces |
| Pack protector/balancer | Raw cell taps, protected load/charge terminals, FET/shunt path, temperature sensing, communication and configuration | BQ28Z610-R1 candidate, not a finished qualified board |
| Solar charger/power path | PV, pack and SYS paths; reverse protection; support inductor/capacitors; configuration/enable/reset and temperature input | BQ25798 candidate and EVM reference; exact custom circuit/BOM needs closure |
| Always-on supply | Protected source input,5V output,3V3 distribution, ground returns, enables/defaults and power supervision | Module allocation exists; installed low-voltage/thermal margin unknown |
| ESP32 controller/Wi-Fi | All used GPIOs, rail input, reset, UART/GNSS, Pi interface, watchdog tick, fault/status, I2C and service access | Wi-Fi is on the ESP32; do not add a fictitious separate radio board |
| Direct GNSS receiver |3V3,GND,TX,RX,PPS, antenna supply/bias configuration and RF connector | Current GPS-18037/MAX-M10S allocation; actual board/jumper revision to verify |
| Active GNSS antenna/coax | SMA mating genders,200mm cable allocation, bulkhead, bias/load, mechanical support | Compact antenna replaces the old magnetic3m-cable unit; do not count both |
| Motor/ESC energy branch | Main protection, branch fuse, independent physical energy-stop pole, ESC input, motor output and separate returns | Actual stall current and power-connector ratings unresolved |
| Steering servo power | ESC BEC-to-servo power/return and steering signal; no parallel connection of BEC with logic5V | Actual BEC/servo voltage/current and connector revision unmeasured |
| Actuator signal gate | Raw steering/throttle, independent permission latch, safe PWM outputs and references | Keep signal contacts separate from high-current drive paths |
| Physical stop/watchdog/POR/rearm/reset | Maintained stop power pole and low-current sense pole, watchdog, latch-clear tree, local rearm, dedicated ESP reset | Generic logic/state evidence; parts/rating/layout still need reconciliation |
| Pi power switch/current measurement | Held compute source, shunt/Kelvin sensing, eFuse, enable/fault, separate switched-rail supervision, output discharge and PWRIN connection | FLT is not PG; INA226 in the older design measures compute, not all battery/motor draw |
| Pi lifecycle/data isolation | UART both directions, shutdown request, heartbeat, poweroff completion, receiving-domain supplies, interface enable and poweroff leakage | Must remain safe with either side unpowered; completion is distinct from heartbeat |
| Pi Zero2W/SD | PWRIN power, lifecycle header, media, USB/debug/HDMI service constraints and power return | Actual workload and boot/shutdown timing unmeasured |
| Camera Module3 | Correct22-way-to15-way500mm camera FPC, orientation and retention; camera powered through CSI | Preserve the specified camera cable; no independent camera5V source |
| Reserve capacitor bank | Eight cells in2S4P, bank+/midpoint/return, cell interconnect, insulation and group sensing/balancing |20Fnominal/12.6Faged model; whole assembly not physically qualified |
| Reserve charging | SYS input, current limiting, bank output, voltage/current/temperature sensing, support switching parts and permission | BQ24640 candidate; exact CC/CV support network needed |
| Reserve health/balance management | Cell-group taps, current/temperature measurement, communication, balancing and startup bias | BQ33100 cold-start bias is unresolved; cannot assume a5V bank starts it |
| Reserve source selection/conversion | Main and capacitor source paths, reverse blocking, priority mux, buck-boost output, feedback/support components and load return | TPS2121/TPS63070 candidate functions; not an implemented complete power island |
| Held lifecycle control supply | Keep the Pi latch/supervision/shutdown path powered during relevant source loss, with correct reset semantics | Inserting a capacitor without changing the old unbuffered-AON latch is insufficient |
| Shared monitoring/control bus | Address/voltage/pull-up ownership, clock/data routing, sensor access and behavior when an assembly is off | A mass inventory alone does not supply a valid I2C/SMBus interconnect |
| Temperature sensing | Distinct pack charger/BMS and reserve monitoring requirements; exact sensors, connectors and placement | Do not replace required independent sensing with one assumed shared thermistor |
| Service/debug | USB and UART service access, power-source exclusion, backfeed protection/constraints and recovery | Both MCU USB connectors and other Pi power paths need explicit service rules |
| Physical interconnect/mounting | Both mates, contacts, precrimp leads or tooling, strain relief, cable cut list, supports, PCB fasteners, weather interfaces and mass | No unnamed zero-mass adapter or omitted connector half |

The final completeness checks must cover every required row and its populated interfaces in both alternatives. Connections deliberately not routed through the carrier still appear as external harness entries. RF and camera cables retain their intended interface type; allocation to a generic large connector is not evidence of an electrically suitable replacement.

Sources: configs/integrated-electronics/design.json; docs/integrated-electronics/design-protocol.md; configs/solar/revision-inventory.json; research/sources/solar-2026-12-02/findings.md; research/sources/solar-revision-2026-12-02/findings.md; configs/pi-wake-battery/protocol.json. Native lab source atc046fa9f576c4b91327e1fbe051918c40cf14f89; current remote merge snapshot has the same tracked tree as verified in the preceding electrical audit. This checklist does not claim a new remote check.
