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
Executed nine ngspice 47 circuits, 20 host lifecycle scenarios and six observation checks. All host properties and observation contracts were accepted. The low-tolerance rail, source-sag rail and 6800 µF passive-discharge cases failed their declared criteria. Full 132-reference BOM, 429-pin map and 81 logical buses are preserved. These are generic circuit and host-model results, not assembled hardware validation.

[Complete immutable raw result directory](https://github.com/pwdel/autonomous-crawler-lab/tree/0baa98518161f6707ed986f97c7d5c18bcfbc362/results/integrated-electronics). Figure and actual screenshot metadata accompany this stage; capture is a later inspection, not a rerun.

## Failures and exclusions
Three circuit threshold failures retained; no simulator execution errors. Nominal converter/eFuse assumptions do not qualify purchased modules. The two CSV source files differed from preregistered Git objects only by CRLF/LF normalization; actual executed byte hashes and exact archive are documented in results/execution-context-20261202.json.

## Interpretation
The observed circuit/model outcomes are bounded by the assumptions. This stage will inform navigation/compute and power-distribution gates; it cannot pass physical acceptance.

## Limitations
No vendor transistor/macromodel, RF link, full switching converter, chemical battery, thermal design, physical breadboard or flashed firmware. Component suffixes, interfaces, off-domain leakage, USB backfeed, actual loads and emergency energy isolation require measured validation.

## Next steps
Use frozen module allocations for EXP-010 enclosure fit; use measured rail/kill/shutdown behavior in a new bench stage before assembly approval.
