# Routed junction carrier and complete alternative comparison

## Question
Can a passive junction carrier preserve the complete candidate's required interfaces within fabrication and layout rules, and when does it improve one- or five-rover cost, assembly effort or installed mass compared with a connector harness?

## Hypothesis
Preregistered before the stage 046 carrier execution. A dedicated junction board can replace selected wire-to-wire junctions while preserving native camera FPC, GNSS coax and separate external power assemblies. Both complete alternatives retain all 25 functions and 89 interface closure IDs. The full-system KiCad schematic is preserved; a separate junction schematic defines the exact routed subset. Expect raw-board promotional prices to be smaller than complete assembly outlay. The preliminary model predicts that a carrier may cost more for one rover and less across five; actual dimensions, minimum lots, contacts, wires, tools and assembly uncertainty can change that ordering. A negative cost or mass result remains a valid result.

Acceptance requires exact schematic-to-pad/net reconciliation, zero unrouted intended junction connections, actual native DRC with no unexplained findings, an explicit outline and mounting/mating geometry, and independent checks preventing undeclared high-current routes or replacement of RF/CSI media. Manufacturing exports must correspond to the final native source and form a complete review ZIP. The ZIP establishes export closure, not electrical or fabrication acceptance of the whole rover. All mass and procurement totals must reconcile to their per-reference records without duplicate batteries, base components, enclosure or board assemblies.

## Inputs and assumptions
Use independently reviewed stages 043–045, their canonical model, requirements, market, construction, protocol, operating envelopes, actual native footprints and electrical limitations. The producing source commit and file digests select the exact inputs. Keep manufacturer dimensions/masses, distributor offers, CAD calculations and engineering assumptions separate. Model one installed battery; compare 750 mAh and 2200 mAh as replacements. The donor purchase includes factory drivetrain components and purchased spares, while installed accounting subtracts removed items. Preserve the 373.7307 g enclosure CAD basis unless a separately recorded revision changes it.

The junction carries only explicitly allocated loads. Main pack, motor, solar and reserve power loops remain off the carrier unless their complete rated implementation is represented and verified. Existing common custom power boards have component BOMs but remain separate layout, assembly and qualification work. The selected Gens pack remains a bench/mass/interface candidate with JP201 open because its guide excludes unattended charging in the installed vehicle. The bounded reserve failures and added stop-sense energy remain part of the design limits; no prior mission simulation is silently recalibrated.

## Procedure
Write meaningful negative tests before implementation. Freeze source, native inputs and tests before each full routing/export attempt. Record actual KiCad 10.0.8/pcbnew, optional router, model-library revisions and hashes, operating system and export tool versions in the manifest. Retain failed routing/DRC attempts. Inspect actual copper, mask, silk, edge, drill, polarity and mating direction, plus assembly and 3D views. An absent manufacturer 3D model must remain absent or be replaced by a clearly identified derived envelope; do not mislabel a guessed body as manufacturer CAD.

Export actual Gerber, drill, assembly drawing, applicable placement/BOM and STEP/3D review files. Verify every ZIP dependency and numerical board dimension against the chosen fabrication services. Recompute the area-based OSH Park rate and eligibility for advertised JLCPCB/PCBWay/AISLER services, preserving observation dates, quantities, manufacturing times and unknown delivered costs. Do not upload or order hardware.

Compute full harness and carrier one/five-rover procurement, installed quantities, spares, shared tooling, wire consumption, installed mass intervals and source classifications. Distinguish purchase outlay from consumed materials and unquoted labor, assembly, shipping, tax and tariff. Screen a single large junction using an explicit pin budget, required fanout, power/return and service separation plus retained native media. State the decision objectives and conditional winners; do not require the PCB to win. Produce a scientific result figure and a separate actual screenshot, with raw evidence hashes and capture provenance.

## Observations and raw results
Not executed. Earlier preliminary BOM estimates do not establish the final routed board dimensions, price or mass.

## Failures and exclusions
No hardware order, fabrication, assembly or energization. The junction export does not complete the separate custom power boards. No real motor/connector heating, stop interruption, payload, enclosure fit, reserve duration, converter stability, charging qualification or installed weighing is implied. Preserve every failed candidate, unexplained native check and missing source as an explicit limitation.

## Interpretation
Pending native routing and complete accounting. A reviewed desktop design can support a bench shortlist while physical acceptance remains pending. A result where both alternatives overlap in cost or mass uncertainty should remain conditional.

## Limitations
Advertised pricing and lead time do not constitute delivered quotes or stock reservations. Modeled wire lengths, board material density, solder, fastening and unmeasured base masses carry uncertainty. Service access, assembly time, workmanship, environmental sealing and physical connector/board fit require later evidence.

## Next steps
Publish the native artifacts, full BOMs and evidence-linked comparison under the power/interface system pages and refresh the committed MCP catalog. Select an explicitly bounded bench build only after pack/use compatibility and actual drivetrain, power-path, stop, reserve and whole-board energy qualification work is defined.
