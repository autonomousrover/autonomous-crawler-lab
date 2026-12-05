# Candidate electrical closure, stage 044

## Run 09, application current and shared conductors

The harness and carrier each have 20 native KiCad sheets and 170 functional conductor paths. Open the matching PDF, SVGs, XML, ERC, physical schedules, installed BOM or fleet orders in `run-09`. The functional schedule's `current_limit_a` describes its application. `application_envelopes` identifies the budget for each segment net. `physical_current_allocations_a` lists the separately traced cuts and plugs, including any higher-current shared trunk. Local PCB traces or internal component paths have no cut/mate entries.

| Native branch | Application allocation | Shared physical wiring |
| --- | --- | --- |
| R402.1 → U401.22 ICAP and R402.2 → U401.21 VCAP | 5.4 V common mode, 1 mA per instrumentation branch. ADI specifies 30 µA **typical** ICAP current at 32 mV in step-down. | Local pickups at the charge shunt. The external charge application remains 0.30 A and bank discharge remains 5 A. |
| BT1.P → R108.1 and BT1.N → U101.1 | 8.4 V / 100 mA gauge supply/sense and reference allowance, including possible balancing and programming. Typical no-flash NORMAL current is 250 µA. Charge-pump and startup peaks require bench checks. | The associated XT60 contacts and main wires each carry a 10 A allocation. |
| R109, R301 and R801 Kelvin pins | 50 mV / 1 mA at the 2 mΩ pack shunt, 5.4 V / 15 mA at the bank shunt, 5.25 V / 15 mA at the compute shunt. | The associated force branches retain their own 10 A, 5 A and 3 A allocations. |
| PFI divider | Q501 switches SYS_COMPUTE onto PFI_FEED, which feeds R523/R524. Both the dedicated input lead and PFI wire use 8.4 V / 1 mA. | Q401 and the converter charge path are on PCB3. |

The register positively assigns 429 distinct physical cut/mate endpoint pairs and 215 authorized physical net/context combinations across both populations. Every functional path checks its ordered native endpoints and all 239 segment-net assignments. Each variant exports 159 cuts and 182 mating rows. The physical resolver rejects unknown or missing contexts on raw pack, shared power, signal and ground nets. A same-net endpoint substitution also requires a new functional review.

All 33 schematic tests and 66 data/economics tests passed. KiCad 10.0.8 matched the model and deliberate opens in both variants. It reported three reviewed BQ25798 pin/flag findings per variant, with zero unexplained findings. All 380 footprint assignments reconciled. Forty page rasters matched the previous visual review.

| Complete population | Harness low / nominal / high | Carrier low / nominal / high |
| --- | ---: | ---: |
| One rover material, USD | 994.20 / 1,223.12 / 1,910.74 | 1,001.71 / 1,237.38 / 1,945.25 |
| Five rovers material, USD | 3,877.12 / 4,527.58 / 6,479.82 | 3,814.62 / 4,465.83 / 6,420.32 |
| Installed g per rover | 1,109.87 / 1,585.67 / 2,078.56 | 1,107.08 / 1,584.34 / 2,078.89 |

Fleet tooling costs $184.72 separately. Shipping, tax, tariff, labor and assembly need quotes. The selected Gens pack requires supervised external charging. JP201 remains open. Bank energy at the 9.94 s deadline, switching and inrush current, motor interruption, ADC configuration and installed mass require physical qualification.

## Superseded run 08, branch and sense operating envelopes

Independent review found that the LTC3350 shunt pickups and BQ gauge branch inherited trunk budgets and that a known rail could pass with an unknown physical context. These original results are retained.

Open either 20-sheet project in `pcb/interconnect`. Its native PDF/SVG, raw ERC and dispositions, pin/net reconciliation, complete wiring schedules, installed BOM and procurement exports are under `run-08`. All 170 circuit paths, 159 cut wires and 182 mating rows per variant now carry an explicit voltage/current basis. The register covers 175 distinct nets used by these schedules, including the shared return. New functional net combinations and unknown return roles fail classification. Refer to `configs/interconnect/operating-envelopes.json` for per-net and per-role sources and assumptions.

| Conductor | Operating envelope for the candidate |
| --- | --- |
| Bank thermistor and its own return | The nominal 5 V INTVCC bias and 10 kΩ R313 give 3.66 V at 0°C using the Semitec nominal 27.28 kΩ. An open sensor approaches the bias rail. The wiring table uses 5.5 V engineering headroom and 0.56 mA. ADI specifies a 5 V nominal regulator. Buffered ADC measurement covers 0–3.5 V, so cold or open sensors can exceed its measurement range. |
| Solar charger CE | Open JP201 leaves U201.13 high through R208 from REGN. The 5.2 V bound comes from TI's 15 V VBUS test. A 0.53 mA allocation covers the 10 kΩ pull-up. |
| Protected pack shunt | R109 force pads 1 and 4 carry the 10 A main return. The separate Kelvin pads 2 and 3 sense 20 mV nominal differential at 10 A. Their engineering allocations are 50 mV magnitude relative to the local return and 1 mA per sensing lead. |
| Dedicated logic and service returns | AON, GNSS, held-control and TMP390 3.3 V returns each use the same 3.465 V and 0.15 A envelope as their feeder. Combined Pi and ESP header grounds cover the live 5 V rails. |

The evidence includes the original 2 failing controls, 30 passing schematic tests, and 66 passing interconnect data/economics tests. KiCad 10.0.8 reported one error and two warnings per variant. Its raw ERC exit was 5. All three exact BQ25798 pin/flag dispositions matched, with zero unexplained findings. The native reference, net and open-pin checks and all 380 footprint assignments passed. All 40 rendered pages matched the previous visual review.

| Complete population | Harness low / nominal / high | Carrier low / nominal / high |
| --- | ---: | ---: |
| One rover material, USD | 994.20 / 1,223.12 / 1,910.74 | 1,001.71 / 1,237.38 / 1,945.25 |
| Five rovers material, USD | 3,877.12 / 4,527.58 / 6,479.82 | 3,814.62 / 4,465.83 / 6,420.32 |
| Installed g per rover | 1,109.87 / 1,585.67 / 2,078.56 | 1,107.08 / 1,584.34 / 2,078.89 |

Separate tooling costs $184.72 per fleet. Shipping, tax, tariff, labor and assembly remain unquoted. JP201 stays open under the selected pack's supervised external charging restrictions. Motor interruption, reserve energy at 9.94 s, transients, ADC configuration, thermal response and installed mass require physical qualification.

## Superseded run 07, physical wiring corrections

Independent review identified inaccurate operating limits for the bank NTC, charger enable, main shunt force return and single-rail signal returns. Run 07 retains the original outputs.

Both 20-page KiCad projects under `pcb/interconnect` have printable PDF/SVG, numbered pad and net comparisons, raw ERC, physical cut and mating schedules, service-source injection, BOMs and one/five-rover orders in `run-07`. Each covers 25 assemblies and 89 closures, with 170 functional conductor paths, 182 mating rows and 159 wire cuts. KiCad 10.0.8 reported three reviewed BQ25798 pin/flag conflicts per variant, one error and two warnings, and exited 5. No unexplained findings remained. The native field, net and NC checks matched 434 harness and 435 carrier references, 1,656 and 1,700 connected pins, and 123 intentional opens each. All 380 footprint assignments reconciled. The 110 covering tests passed.

A dedicated 20 AWG feed connects F1102.2 to the Omron power contact and a separate 24 AWG feed connects F1102.2 to its sensing contact. Removing either cut in the physical model opens only its destination screw terminal. Both AON 5 V feed and return now run 115 mm on 20 AWG to the ESP fanout. Their lands are PCB11.36 and PCB11.35 respectively. The PV feed and return share a 12 V / 0.5 A envelope, and the 5 V compute shunt Kelvin conductors allow 5.25 V common mode. The J8.2/.4 mating rows identify live 5 V contacts. Each of the six fitted OEM cable splices appears in its cut row and has one billed 20 mm sleeve.

With the stop released, R719 and the R720/R721 divider load the protected pack. R722 and R703 each draw 0.33 mA at 3.3 V. Absolute sensing loss is **0.244–0.428 Wh/day** across 6–8.4 V before regulator losses. Use the **0.218–0.402 Wh/day increment** only with an energy baseline that already includes R703 at 0.026136 Wh/day.

| Complete material order or installed mass | Harness, low / nominal / high | Carrier, low / nominal / high |
| --- | ---: | ---: |
| One rover, USD | 994.20 / 1,223.12 / 1,910.74 | 1,001.71 / 1,237.38 / 1,945.25 |
| Five rovers, USD | 3,877.12 / 4,527.58 / 6,479.82 | 3,814.62 / 4,465.83 / 6,420.32 |
| Installed g per rover | 1,109.87 / 1,585.67 / 2,078.56 | 1,107.08 / 1,584.34 / 2,078.89 |

The carrier adds $14.26 for a single material order and saves $61.75 for five. The nominal installed mass difference is 1.33 g within overlapping estimates. Separate crimp tooling costs $184.72 per fleet. Shipping, tax, tariff, labor and assembly remain unquoted. Single-donor/one-installed-pack accounting includes explicit off-vehicle spares. The Gens pack requires supervised charging outside the vehicle, so JP201 remains open. Actual connector fit, inductive interruption and stall current, reserve energy at temperature, the 9.94 s timeout and assembled mass remain qualification gates.

## Superseded candidate, run 06

Independent re-review rejected its stop-terminal graph, branch limits, four-sleeve BOM and released-stop loss. The original measurements and estimates below are retained to show the correction.

Open the harness or carrier project in `pcb/interconnect`. Both have a sheet index and 19 functional sheets. Read the raw KiCad XML, PDFs, SVGs, ERC, physical schedules, installed BOM, orders and execution log in `run-06`. The `visual-review-04` images show the native sheets shared by runs 04–06.

| Per complete rover | Harness | Carrier |
| --- | ---: | ---: |
| Native references / connected pins / individually verified NC | 434 / 1,655 / 123 | 435 / 1,699 / 123 |
| Installed BOM rows | 519 | 506 |
| One rover material range, USD (nominal) | 993.70–1,908.24 (1,222.12) | 1,001.21–1,942.75 (1,236.38) |
| Five rovers material range, USD (nominal) | 3,874.62–6,467.32 (4,522.58) | 3,812.12–6,407.82 (4,460.83) |
| Installed mass, low / nominal / high, g | 1,109.01 / 1,584.70 / 2,077.43 | 1,106.21 / 1,583.37 / 2,077.76 |

Each variant covers 25 assemblies, 77 electrical interfaces with 170 conductor paths, 10 mechanical interfaces and two service/layout closures. There are 182 physical mating rows and 158 distinct cut lengths. The native component fields, electrical pin types, connected nets and open-pin identities agree with the frozen component model. The footprint audit checked 380 symbol assignments using KiCad's pad data. KiCad 10.0.8 reported one error and two warnings in each variant and exited 5. All three exact BQ25798 pin/flag findings matched the previously reviewed dispositions. The final runner exited 0. The covering Python suite passed 105 tests.

The balance adapter connects only the cell midpoint. The main pack plug carries both raw current leads. Dedicated 20 AWG returns close the main compute, bank and control loops. The drive circuit retains independent steering and throttle traces on a two-header adapter. The stop uses an A22-01S sense pole on the same mechanism as the standard NC power pole. At a 6–8.4 V supply the 4.7 kΩ wetting resistor consumes 0.184–0.360 Wh/day. With the modeled translator and pull resistors the total is approximately 0.218–0.402 Wh/day before regulator losses. The 2 A fuse and 1.5 A drive operating envelope require physical motor and interruption testing.

Service-source injection walks physical wires, header contacts and factory ESP diodes. Eleven accessible supply points reach vehicle electronics when mated. Removing the listed connectors separates each accessory source from the vehicle. Both Pi 3V3 pads, all eight J8 grounds and all documented ESP header power/return pads remain visible at the module boundary.

Ordering includes one complete donor and one installed 2S pack. Each independent fleet order lists $184.72 crimp tooling separately. Shipping, tax, tariff, assembly and labor need quotes. The 1.33 g nominal carrier saving is smaller than the installed-mass uncertainty. Actual pack pinout, charging authorization, current capability, thermal behavior, reserve energy and shutdown timing remain physical gates. Gens requires supervised charging outside the model. JP201 stays open. The 9.94 s shutdown timer exceeds the reserve budget at 6 W and the five-second case can also fail at component limits.

Runs 04 and 05 preserve the review corrections and the additional input-source checks respectively. Their inventories include two incidental local KiCad project preferences. Run 06 inventories only committed sources and includes the interconnect data and economics regressions. Every producing commit and CLI return code is recorded in its manifest.

## Historical runs 01–03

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
