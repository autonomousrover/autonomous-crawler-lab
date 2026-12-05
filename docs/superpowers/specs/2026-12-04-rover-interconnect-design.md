# Rover interconnect, schematic and prototype comparison — proposed scope

Date: 2026-12-04. Status: approved by the user on2026-12-04; implementation and Pages/MCP publication authorized.

## Objective

Determine when a small custom PCB is cheaper, faster or lighter than connector-based wiring for the complete latest solar-rover design. Deliver the researched vendor/tool comparison, full system schematic, native open-source breadboard review layout and bounded electrical simulations, two implementation alternatives with complete bills of materials, and mass/cost comparisons for one and five rovers. No hardware purchase is part of this study.

## Baseline and completeness boundary

The accompanying `required-interface-checklist.md` expands this boundary into25 functional assembly/interface requirements, separately from the BOM. `quantity-and-mass-comparison.md` and the source-backed JSON observations record independent sourcing progress before layout approval.

Retain ESP32 primary control, onboard Wi-Fi and direct GNSS, externally switched Pi Zero 2 W with Camera Module 3, P126 solar panel, one shared 2S battery, solar charger/power path, independently protected pack, backup supercapacitor bank and its charger/mux/converter/monitor, motor/ESC/servo, independent actuator inhibit and physical stop, reset/manual rearm, voltage/current/temperature sensing, service/debug and every cable/connector/return path. Include a 2200 mAh battery comparison alongside the original reference; capacity is not charging qualification.

The old 132-reference bench BOM and 429-pin map are inputs, not the final integrated design. Reconcile their old REG2, camera cable and antenna choices with the later 151-row solar inventory. The old carrier is incompatible with current control pins. Solar charger/BMS/reserve circuitry must not disappear into unspecified module boxes: use documented purchasable assemblies with their actual interfaces, or expand custom assemblies into their supporting-component schematic and BOM. Separate proprietary purchased-module internals from custom circuitry we must supply.

## Alternatives to evaluate

1. Modular harness/prototyping assembly with separately replaceable subsystems and stocked connectors; include both housing halves, contacts, adapters, mounting and required tools.
2. Central carrier/junction PCB with subsystem-specific connectors or selected soldered connections; compare actual removed harness hardware against added board, headers, retained external connectors and assembly.
3. One large multiway connector / more integrated PCB as a screening alternative. Test whether it really reduces cost and mass after fanout, power ratings, pin count, serviceability, grounding and assembly. Do not assume a shared large connector eliminates mating or cable costs.

Select and explain the two useful finalists, ordinarily harness and carrier. Report dominated alternatives and uncertainties rather than claiming a universal optimum.

## Tools and vendor study

Review current EAGLE availability and licensing using Autodesk primary sources. Use KiCad for native system schematic, electrical-rule checks, PCB layout, netlist, fabrication exports and 3-D review. Use Fritzing for the native breadboard drawing and human-readable assembly layout; use ngspice for electrical behavior where valid models exist. Inspect native files and actual exports/screenshots. Label display-only module representations and behavioral equivalents; do not imply firmware, RF or complete converter simulation.

Review JLCPCB, PCBWay, OSH Park and AISLER for low-volume prices, minimum order quantities, fabrication/assembly requirements, lead times and shipping uncertainty. Collect dated DigiKey/manufacturer listings for candidate connector families, mating parts, individual contacts, precrimped leads, off-the-shelf prototyping alternatives and tools. Record stock and pack/reel quantities; use quantity-one/low-volume prices rather than reel prices. Preserve observed listing prices separately from an actual checkout quote. Do not upload or purchase a board as part of collecting public requirements.

## Ordered stages and deliverables

### 043 — Sourcing and preliminary cost decision

Question: under what board sizes, quantities and labor/shipping assumptions does a PCB beat a harness? Produce source snapshots, vendor matrix, connector-family matrix, full required-interface list, and preliminary one/five-rover cost model. Include USD material cost, order minimums/spares, shipping/tax/tariff uncertainty, assembly and one-time tools, and labor break-even scenarios. A bare PCB price is never a populated-system price.

### 044 — Full schematic and interface closure

Produce native hierarchical KiCad schematics and readable PDF/SVG exports. Every assembly and required port must link to a net, voltage domain and BOM reference; every custom IC support circuit must be accounted for. Include battery cell taps, thermistors, charger configuration, main and branch protection, power return boundaries, compute isolation, shutdown completion, antenna bias and service backfeed paths. Maintain an interface schedule specifying both ends, connector/contact MPNs, mating polarity/orientation, pin/net, wire gauge/length assumptions and current/voltage limits. Retain operating-envelope assumptions and unresolved hardware qualification as explicit gates.

### 045 — Breadboard review and electrical experiments

After the cost comparison and full schematic, generate an editable Fritzing project with labeled rail splits, numbered breadboard rows, jumper/cable list and separate off-board soldered power assemblies. Show the entire system, including solar/battery, on screen. Keep motor, battery, solar charge and high-current reserve paths off solderless breadboard contacts; their external interfaces still appear and are accounted for. Run bounded ngspice/logic cases for rail margins, inrush, off-domain/backfeed, stop/reset and shutdown/reserve behavior. Preserve failed cases and explain model limits.

### 046 — Carrier layout, final comparison and BOM/mass

Produce a native KiCad carrier layout, footprint/connector reconciliation, DRC/netlist results and Gerber/drill/assembly-review exports. Recompute fabrication cost from actual dimensions. Deliver separate complete BOMs for the harness and PCB alternatives, shared electronics versus interconnect-specific costs, quantity-one/five procurement totals, installed mass and uncertainty by source class. Include battery, enclosure/mounts, wire/contact/connector masses and base vehicle boundary exactly once. Do not reuse unexplained 20 g/25 g custom-board allowances as measured or supplier weights.

## Acceptance and verification

- Preserve original evidence and historical tool versions; new studies receive new stable IDs.
- Register planned stages before execution; preregister hypotheses, acceptance criteria, scenario bounds and exact input hashes.
- Check completeness against a separate required-subsystem/port list. Deleting an entire required assembly or connector must fail validation, including simultaneous deletion from the BOM and net map.
- Reconcile native schematic nets, connector pinouts, breadboard jumpers, PCB netlist, BOM population and power/mass accounting.
- No duplicate battery, module internal parts, old converter, connector contacts or native printed mass; no unknown cost/mass represented as zero.
- Run relevant electrical/ERC/DRC checks and meaningful limiting/fault tests; record exceptions and failed cases with scope.
- Capture figures, native editable files, raw traces and separate actual screenshots with tool/version/source/time provenance; one integration owner writes registries and hierarchy.
- Mark conclusions as research/layout/model evidence. No simulated result grants charging, thermal, payload, braking or autonomous vehicle acceptance.

## Research workflow

Work in the existing isolated lab checkout and synchronize the documentation overlay after committing reviewed evidence. Use Research Workflow recording/audit/visual/graph/publication guidance and the project roles. Keep the documentation hierarchy authoritative; do not create a second milestone overlay. Refresh the searchable MCP catalog only after the new evidence is committed and verified, preserving its source snapshots.

## Initial primary-source findings

- Autodesk ended ordinary EAGLE access/support on 2026-06-07; old perpetual-license exceptions are distinct. https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/Autodesk-EAGLE-Announcement-Next-steps-and-FAQ.html
- KiCad is open source under GPLv3. https://www.kicad.org/about/kicad/
- Fritzing is open source and provides native breadboard views; current release listing is 1.0.8. Its available simulation models do not cover the complete rover. https://fritzing.org/ and https://github.com/fritzing/fritzing-app
- JLCPCB advertises selected prototype orders from $2/five boards; PCBWay advertises $5/ten qualifying boards. These are bare-board offers before project-specific delivery/assembly. https://jlcpcb.com/help/article/how-do-i-place-an-order and https://m.pcbway.com/activitypcb.aspx
- OSH Park's standard two-layer service is $5/in² for three boards, shipping within 9–12 calendar days. https://docs.oshpark.com/services/two-layer/
- DigiKey's observed four-position Micro-Fit example lists $0.42 female housing and $0.68 male housing, with contacts separate; a four-position PCB header lists $1.45. Whole-connection pricing is required. https://www.digikey.com/en/products/detail/molex-llc/43025-0400/WM1784-ND/252497 and https://www.digikey.com/en/products/detail/molex/0430450400/252527

## Review checklist

- [x] Explore the current repositories and preceding electrical audit.
- [x] Preserve every explicitly requested subsystem and deliverable in this proposal.
- [x] Present three architectural approaches and fair comparison boundaries.
- [x] Review proposal for scope omissions, contradictory units and unsupported completion claims.
- [x] User approved the proposed scope before implementation (2026-12-04).
- [ ] Write the implementation plan and register the studies.
- [ ] Execute and independently review the deliverables against this checklist.
