# Candidate electrical closure, stage 044

**Runs 01–03 are historical candidates. Independent physical review rejected run 03 despite its native pin agreement.** Its balance plug could bypass the main disconnect, an auxiliary MOSFET could clamp the discharge gate, and its main compute return depended on signal wiring. Additional defects affected service-source exposure, physical termination, contact loading, mass and acceptance checks. Retain the numbers below as the original comparison.

Open either rover KiCad project under `pcb/interconnect`. Each has a sheet index and 17 functional sheets. The labels are electrical connections. Select a net or use the exported netlist to trace continuity. The installed BOM includes harness stock, donor contents, board, enclosure and attachment material as well as native schematic symbols.

## Native results

| Run | Frozen producing commit | Raw findings per population | Reconciliation |
| --- | --- | --- | --- |
| 01 | 0ca3a533 | 16 undriven power inputs, two common-output pad conflicts | Zero pin differences. Runner exited 1. |
| 02 | f0c63e21 | One error and two warnings | Sixteen individual source annotations and two shared-output pad descriptions in place. Raw ERC retained. Runner exited 1. |
| 03 | 261baed1 | One error and two warnings | All three exact flag/pin pairs matched source-backed dispositions. Zero unexplained findings, 368 footprint assignments checked. Runner exited 0. |

Every raw ERC report is present. In run 03 KiCad returned 5 for each invocation with `--exit-code-violations`. U201.10 connects to ground as required for the unused second FET driver in TI's single-ACFET-pair configuration. U201.22 and U201.23 are the common battery power port, intentionally connected at the protected source. The accepted UUID pairs, exact nets, matching source terminals, datasheet references and original severities are in each `erc-disposition.json`. An additional or changed pin pair fails the check. [TI BQ25798 Rev C, Table 5-1 and §7.3.5.3](https://www.ti.com/lit/ds/symlink/bq25798.pdf)

Run 03 has 25 required assemblies, 89 interfaces and 262 named nets. The harness has 412 native references and 1,446 connected pins. The carrier has 413 and 1,490. Each has 198 deliberate open pins. The extra carrier reference represents the 44 numbered rear wire lands integrated in the estimated junction PCB. Each exported population has 170 named functional conductor paths, 106 physical mating rows and 158 cut lengths. The mating schedule includes native RF, CSI, Pi, barrel and pack connections. The raw pack thermistor remains local to the protection board. The two temperature-inhibit receivers have separate remote pulls and receiving-side defaults.

## Preliminary order and mass

| Complete-rover population | One rover material USD | Five rovers material USD | Installed g per rover, low / nominal / high |
| --- | ---: | ---: | ---: |
| Harness | 1,089.13 | 4,127.63 | 1,050.53 / 1,544.53 / 2,058.91 |
| Carrier | 1,103.39 | 4,065.88 | 1,049.69 / 1,544.30 / 2,059.42 |

Each complete-fleet order separately lists a $184.72 crimper. Shipping, tax, tariff, labor and assembly need quotes. The nominal single-rover carrier costs $14.26 more. For five it costs $61.75 less across the fleet. Its nominal installed mass is 0.225 g lower within overlapping estimation intervals. The shell/strain-relief geometry, provisional 50 × 65 mm carrier and board batches materially affect the comparison. Use stage 046's final fabricated-area model when available. All estimates and observed prices are identified per MPN. Installed lead consumption and cash purchases of full spools use separate quantities. The donor purchase includes the stock motor and servo. The discontinued-use 750 mAh pack, supplied charger and original RX/ESC are off the installed rover.

## Operating limits

JP201 remains physically open. The actual G-Tech cell-tap connector, pin order, battery charging authorization, interruption ratings, layout parasitics, converter stability, timing and temperature require evidence from the actual assemblies. The original loss-of-reserve and retained-charger-permit failures are preserved in the protocol.

The 9.9405 s hardware timeout at 6 W needs 59.64 J. A nominal 4.86 V ready threshold and 4.025 V converter cutoff yield only 35.05 J at 12.6 F and assumed 75% efficiency, even before ESR and standby loss. At low-ready/high-cutoff tolerances the usable energy falls to about 20 J. The opposite tolerance corner may prevent the ready signal entirely. These outcomes and thermal-sensor disconnects are explicit stage 045 cases. The stage demonstrates native topology and accounting. Hardware charging, braking, runtime and autonomous operation remain unqualified.
