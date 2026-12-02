# EXP-009: full navigation electronics and power lifecycle

## Question
Can a complete candidate wiring and power design meet declared rail and lifecycle constraints under faults?

## Hypothesis
An independent actuator latch inhibits motion on reset, watchdog loss or stop, while a separate Pi latch preserves power until an observed clean shutdown. Generic voltage tolerance, impedance and capacitance corners are expected to expose failures. Acceptance is the frozen protocol and every retained host property; it is not hardware qualification.

## Inputs and assumptions
Inputs are configs/integrated-electronics/{bom.csv,pin-net-map.csv,design.json,source-ledger.json,protocol.json} and docs/integrated-electronics/design-protocol.md. The candidate uses ESP32-S3-DevKitC-1 v1.1, Pi Zero 2 W, Camera 3 Standard, MAX-M10S and two Pololu regulators. BOM includes passives and DNP alternatives; custom safety assemblies need soldering and review. V/A/ohm/F/s units are explicit. No random inputs. Battery disturbance and behavioral output sources are independent: no battery-energy or thermal inference.

## Procedure
Freeze source/config/protocol/tests in Git before execution. From lab root run `/private/tmp/crawler-execution-venv/bin/python -m experiments.integrated_electronics`. Use ngspice 47 with exact expanded decks and raw data. Exact Python, NumPy and Matplotlib versions and input hashes are captured in the run manifest. Run every circuit and host case defined by the committed protocol; keep failures. Publish overview and logical net-bus/breadboard wiring views, raw pin map and full BOM. These are connectivity plans, not a routed physical breadboard or current-qualified PCB.

## Observations and raw results
Not executed. Figures and separate actual browser screenshots will be recorded after execution against a committed raw result preview. Capture provenance remains separate from simulation versions.

## Failures and exclusions
No cases may be excluded for unfavorable outcomes. A low 5 V tolerance plus eFuse/shunt/path drop and slow passive discharge are expected failure corners. A simulator execution error must retain its deck/log and be reported separately from a failed design threshold.

## Interpretation
No observations yet. This stage will inform navigation/compute and power-distribution gates; it cannot pass physical acceptance.

## Limitations
No vendor transistor/macromodel, RF link, full switching converter, chemical battery, thermal design, physical breadboard or flashed firmware. Component suffixes, interfaces, off-domain leakage, USB backfeed, actual loads and emergency energy isolation require measured validation.

## Next steps
Use frozen module allocations for EXP-010 enclosure fit; use measured rail/kill/shutdown behavior in a new bench stage before assembly approval.
