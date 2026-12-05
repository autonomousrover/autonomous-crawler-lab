# Complete solar-rover electrical schematic and interfaces

## Question
Are all assemblies, custom support circuits, native interfaces and protection/control connections represented in a reconciled candidate schematic and bill of materials?

## Hypothesis
Preregistered before native CAD execution: the historical132-reference bench list is insufficient for the latest solar assembly. Expanding the charger, protector, reserve manager and held Pi lifecycle circuitry will add accountable parts and reveal differences from the old board allocations. A source-derived candidate can close enumerated connectivity without establishing physical qualification.

Acceptance: all25 independent assemblies and89 named interfaces represented in both harness/carrier populations; each independently specified supply/data/return conductor traverses its intended native pins and sourced transformations. Every custom circuit includes supporting passives, protective devices, configuration, reset/default state and power pins. Both source and return paths must survive independent omission tests; unrelated native CSI conductors remain separate. One shared battery and eight actual reserve cells are counted once. Actual KiCad export must load all sheets, report ERC findings, and reconcile exported pin/net sets with the canonical model. Review every exception explicitly. Physical charging/autonomy acceptance remains open even if connectivity checks pass.

## Inputs and assumptions
Use configs/interconnect requirements/model/protocol/market and the source-linked power-reference-audit under research/sources/interconnect-2026-12-04. Proposed LTC3350 charger-only management replaces BQ24640/BQ33100 population; preserve the old manager's incompatible5V cold-start case. Keep high-side battery protection, low-side Kelvin shunt, independent cell-temperature/OV sensing, appropriate native camera/RF cables and separately supplied held shutdown logic. Component ratings/setpoints are engineering choices until layout/measurement confirms them. Current, wire, fuse, timing, mass and price assumptions remain explicitly labeled.

## Procedure
Commit component choices, source revisions, design envelope, tests and source/protocol before the final native export. Use official KiCad10.0.8 executable and retain its version/image digest, exact command, source commit and input/output SHA256. Export hierarchical native schematics, netlist, SVG/PDF, BOM and interface schedule. Run actual ERC, compare native topology with canonical model, inspect every sheet and retain failed exports/checks. Independently review manufacturer pin maps, positive and return power paths, midpoint/NTC access, reserve telemetry/charge/discharge shunts, source-loss shutdown with ESP absent, service backfeed dispositions and all custom support parts.

## Observations and raw results
Execution pending. Sourced design review identified the previous BQ33100 startup limit, the shared actuator/Pi latch supply problem and high-side protector topology. These are inputs to the candidate, not evidence of an energized assembly. The detailed producing manifest and all native outputs will be linked after execution.

## Failures and exclusions
Preserve the old5V manager cold-start negative control and any ERC/native-export failures. An available chip/reference board does not qualify a custom PCB. Unknown battery chemistry/installed charge permission keeps charge authorization unqualified. RF/CSI cables are native links, not generic jumper substitutes.

## Interpretation
No native schematic completeness result claimed before execution and independent review. Circuit enumeration/connectivity and real operating safety are separate conclusions.

## Limitations
No hardware has been fabricated, purchased, wired, weighed or energized. No physical charger stability, fault interruption, cell mismatch/temperature, motor stall/thermal or OS shutdown latency has been measured. PCB carrier geometry is tested separately in046. Declared/sourced transfers do not simulate undocumented IC internals.

## Next steps
Use the reviewed native model for breadboard/rail experiments045 and carrier046. Preserve unresolved device and pack qualification as explicit system gates in the authoritative documentation hierarchy; select the next bench measurements from actual failed cases.
