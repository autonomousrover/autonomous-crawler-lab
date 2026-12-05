# Native rover fixture and bounded electrical experiments

## Question
Can the complete candidate be represented in an editable, inspectable breadboard fixture with faithful wiring, and which declared rail, reserve, reset, isolation and Pi lifecycle cases succeed or fail?

## Hypothesis
The preregistered protocol required all 25 functions and 89 interface items, a genuinely loadable Fritzing project, numbered board holes and jumpers, and explicit external power paths. Source/return loops for pack, motor, charging and reserve were to remain off solderless contacts. Native connectivity and physical buses had to be checked independently of a picture. The analog and lifecycle models were to retain low-input, reserve-energy and source-loss failures and state their assumptions.

Before the full run, a root notebook arithmetic error was corrected in `6b2687d`; the accepted circuit protocol and tests already used the correct equation. At nominal 4.86→4.025 V, 12.6 F stores 46.74 J and gives 35.05 J at an assumed 75% conversion efficiency before ESR and standby. That leaves limited idealized margin over 30 J. Adverse thresholds and the 59.64 J full-timeout demand were predicted failures. The correction and original text remain in Git history; it was not a post-result change to the model.

## Inputs and assumptions
Accepted circuit source is `1bad75fd1d3c325ec945092d500d7b6dd06c1e3c`, native stage 044 run 09. The corrected fixture and electrical producer is `fac6e8d7125a22ae36805157ea8675569f0d293c`; evidence is `e134755b98aa95ed3e54e2e3c9440ea470b1f8cf`, under `results/rover-breadboard/run-03/`. The fixture README, connection/pin CSVs and electrical protocol identify assumptions, source equations, actual boundaries and excluded behaviors.

Off-board custom power assemblies are candidate circuits, not purchased or fabricated modules. Their exposed pins and schematics are explicit, but physical switching-converter layout, stabilization and qualification are separate work. The two breadboards have passive observation tails and jumpers. Fixture-material estimates of $11.30–28.50 exclude board fabrication/population, tools, test instruments, labor and delivered charges. They do not enter installed rover mass. Selected pack handling still excludes unattended installed solar charging; JP201 remains open.

Load, source impedance, efficiency, ESR, leakage equivalents, capacitor aging, event waveforms and ideal logic timing are modeling assumptions. Device threshold equations and selected native values are manufacturer inputs. No load, weight, shutdown latency, RF performance or motor temperature was measured. Drawing a module does not simulate its complete firmware or undocumented internal electronics.

## Procedure
Write failing controls, generate the editable archive and custom parts, and compare actual FZ/FZP buses and wire endpoints with the accepted XML and physical schedules. Check actual Fritzing-export wire geometry and pin graphics, not only process exit. Freeze source before a new full native/numerical run. Retain previous attempts and model errors.

Run 03 executed on 5 December 2026, 03:48:20–03:48:32 UTC. Actual tools were Fritzing 1.0.1-1+b4, fritzing-parts 0.9.6~unreleased-1, Qt 5.15.15, ngspice 47, Python 3.11.15, NumPy 2.4.6 and matplotlib 3.11.2. The separate browser check used Node 26.13.1 and Chrome 158.0.8127.108. The manifest stores exact commands, 28 input hashes and 204 output hashes; both disk and Git blobs matched independently. Latest covering execution passed 115 tests.

Actual browser screenshots are separately source-pinned in `results/interconnect-captures/stage-045/`. Current run-03 COAX, BB1 and held-rearm views were captured from the committed viewer; prior run-02 desktop/mobile controls and the initial failed viewer captures remain. The capture API's engine/version is unavailable and recorded as such, independently of the Chrome test version. Standard scientific plots and native SVG exports are not screenshots.

## Observations and raw results
Fritzing loaded the real archive and exported its views. The breadboard deliverable contains 63 custom part definitions, two stock numbered half boards, 421 native instances, 356 physical/fixture wires and 731 exposed custom pin graphics. All actual exported wire geometries and labels matched. The incidental Fritzing schematic/PCB view exports are not full electrical schematics or routed PCBs; the complete electrical source is the accepted KiCad project. Core-part license/author attribution accompanies the editable project.

Each of the 159 wire cuts and 182 mating rows is represented by literal endpoints. Eight fixture tails use existing numbered lands on a bench copy of PCB11; six jumpers use real board holes. Row A–E and F–J buses are distinct. BB1-W is observation reference and BB2-W is PI_OFF_COMPLETE, with independent board ownership. The purchased PV pigtail's supplied negative lead is explicit and not billed a second time. Pack, motor, solar and reserve currents have external paths.

The corrected native coax places its four center ports on the documented continuous inner conductor, retaining local KiCad labels and a separate shield. Opening either mate removes the end-to-end connection. The unbuilt PCB1/PCB5 fixture keeps three power-jumper endpoint islands separate until their scheduled 20 AWG links are fitted. It assumes no unverified parallel copper. This physical construction contract must survive later board layout.

The run retains 33 actual ngspice trials, 22 sampled lifecycle trials and 15 bounded qualification records. Every analog trial has its expanded deck, raw vectors and console; lifecycle traces include post-transition state, energy through the timestamp and separately named clean/timeout/UVLO events. Forward-Euler integration advances the next interval. The smaller time-step comparison preserves dispositions with maximum delivered-energy change about 0.01508 J; worst 5 ms energy residual is about 0.00335 J.

| Case | Recorded modeled outcome |
| --- | --- |
| Supply | Pi 4.84586 V nominal; 4.65622 V stress case fails the 4.75 V criterion. A lower source without reserve produces 0 V Pi and degraded logic. |
| Inrush | The 470/6800 µF load cases peak at 0.619/2.151 A under the declared ramp model. The 1.4 Ω overload reaches the assumed 3.031 A limit and only 4.237 V. These are not real Pi startup measurements. |
| Reserve | A continuous 6.03 W model crosses the loaded 4.025 V cutoff at 8.005 s fresh and 4.795 s aged. Both fall short of the 9.9405 s full timeout. The aged five-second case and adverse ready/cutoff corner fail with the stated losses. An adverse readiness target can also be unreachable. |
| Pi lifecycle | Fresh completion can finish shutdown after source loss, including absent ESP and recovery of main power during shutdown. Stale boot/completion, invalid rail qualification, unheld control and energy-limited cases retain distinct outcomes. With healthy main and absent ESP, the modeled normal session remains on through the observation window. |
| Interface | Independent GPIO1 low removes data OE while the ESP, Pi and PG remain high. GPIO40 requests graceful shutdown in this candidate and does not immediately open the eFuse; older host isolation semantics require migration. |
| Stop/rearm | An actual XSPICE rising-edge DFF with dominant asynchronous clear remains inhibited when a button is held through ESP, GPIO9 or POR recovery. Only a fresh eligible edge rearms. The separate energy pole remains powered through logic events and opens independently. |
| Off-domain/service | Declared leakage equivalents and USB source-injection cases expose the relevant paths. Physical disconnections remove their modeled sources. Aggregate real leakage, transients and external equipment behavior remain unqualified. |
| Charge and sensors | Open HOT/COLD leads, loss of sensor bias or unplugging withdraw the modeled permission. Stuck-high output can conceal a trip; return-open is unsupported. The open charge link rejects default-current reset even with stale permit, while a fitted link exposes the retained unsupported case. |
| Continuous overhead | Complete released stop sensing consumes 0.244–0.428 Wh/day before conversion losses. The smaller incremental figure applies only to an older baseline already including R703. Prior mission traces omit this new debit. |

## Failures and exclusions
Run 01's embedded native SVG failed its draw handler, leaving an unreadable whole-system view. Actual screenshots and console errors were retained. Run 02 fixed the HTML/SVG ID mapping and native zoom, but independent review found an open coax center, three unintended native bus bypasses and level-sensitive stop rearm. It also found mixed trace sampling, missing independent GPIO1 stimulus and expanded accessible names. Run 03 corrected all six, with independent review passing the declared desktop criteria. All earlier evidence remains intact.

The superseded BQ33100/5 V startup control fails its manufacturer startup boundary. Selected LTC3350 startup qualification is a declared operating-limit check, not a vendor switching-loop simulation. No complete ESP/Pi firmware, motor thermal, RF, contact-bounce, environmental, converter-control-loop or physical safety simulation is claimed. No hardware was ordered, assembled or energized.

## Interpretation
The fixture and bounded models are now reviewable and reproducible. They expose concrete reserve and supply constraints instead of proving the unit can operate autonomously. A shorter measured task, a changed reserve or a different admission policy needs a new defined experiment. The current model also reveals a normal-session dependency on the ESP while main power remains healthy.

## Limitations
Actual copper/current division, connector and pack identity/fit, load and shutdown profiles, source isolation, safe motor interruption, sensor fault coverage and installed weight require physical evidence. The fixture needs properly laid-out off-board power assemblies before corresponding physical power-stage tests. Source and load equivalents do not grant autonomous charging permission. Historical mission results retain their original mass/energy assumptions.

## Next steps
Constrain the passive junction carrier and final complete BOM comparison in stage 046 with these recorded limits and isolated-land requirements. Publish the source-linked viewer, figures, raw/native downloads and searchable MCP records while keeping hardware/system acceptance pending. Measure whole-board load, real shutdown energy, supported pack/charging behavior, reserve performance and drivetrain/stop capability before field acceptance.
