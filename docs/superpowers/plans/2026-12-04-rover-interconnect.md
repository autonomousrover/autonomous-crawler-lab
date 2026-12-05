# Complete Solar Rover Interconnect Study Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `$subagent-driven-development` to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Finish the user-approved complete-rover connector/PCB study with native schematics and breadboard/PCB files, bounded electrical experiments, costed alternative BOMs and installed mass, then publish structured Pages/MCP evidence.

**Architecture:** One validated JSON electrical/economic model supplies native-file exports and procurement/mass reports. A separate required-interface list detects whole-subsystem omissions. Harness and junction-carrier alternatives share the same functional electronics, with every solar/battery/reserve/control interface represented and each alternative's interconnect differences counted explicitly.

**Tech Stack:** Python3.11+, pytest, KiCad, Fritzing, ngspice47, SVG/HTML review, existing Research Workflow and Engineering Story runtimes, research-mcp0.1.0. Capture actual installed execution versions; do not replace them with latest-release listings.

## Global Constraints

- User approved the written study on2026-12-04 and explicitly authorized publication to the existing Pages site and searchable MCP overlay. No hardware purchase/order is authorized or required.
- Work only in `/private/tmp/afton72-lab` on `research/solar-interconnect-study`; root integrates the registry, source map and final publication. Native original checkout remains preserved. Check the durable ledger before dispatching work.
- Preserve the full scope in `docs/superpowers/specs/2026-12-04-rover-interconnect-design.md`. Do not replace missing deliverables with a report that they would be useful later.
- Planned IDs: interconnect-sourcing-043, electrical-interface-closure-044, rover-breadboard-045, junction-carrier-046. Root registered these before execution. One integration owner writes registry/events/hierarchy.
- All25 functional requirements in `research/sources/interconnect-2026-12-04/required-interface-checklist.md` survive. Include source, battery, protection, charger, reserve bank/charger/mux/converter/manager/startup bias, held lifecycle control, ESP/Wi-Fi/GNSS/antenna, Pi/camera/SD, actuator/servo/motor/stop, monitoring and service paths.
- Native KiCad schematic and Fritzing project must be actual loadable CAD files. SVG pictures alone do not satisfy native design requirements. Keep electrical net continuity consistent with every native representation.
- A bought module may encapsulate its documented internals. A custom board cannot be an unspecified module allowance: give its supporting circuit, component references, exact candidate MPNs and footprint/assembly requirements.
- Do not count oldREG2, old antenna/camera cable, a second battery, module internals or assembly mass twice. Count both connector halves and contacts. Keep CSI/RF interfaces appropriate to their native links.
- Current/voltage/wire/fuse choices are explicit design-envelope assumptions until measured. High-current power stays off solderless breadboard contacts. No simulated/layout result passes hardware or autonomous acceptance.
- Source kinds distinguish manufacturer facts, distributor observations, calculations and assumptions. Unknown required mass/cost is never zero. Report material-only totals, delivered-cost uncertainty, tooling, labor, quantities purchased and installed quantities separately.
- Commit source/protocol/tests before producing new analysis runs; retain failed cases and all manifests. Native layout exports, input/output hashes, figures and separate actual screenshots are required. Do not redistribute full scraped vendor pages as reports; publish structured facts, citations and hashes, retaining raw page cache locally.
- Every implementation task uses meaningful failing tests first. Each task has an independent spec-and-quality review before the next implementation task. Do not run multiple implementation agents concurrently.

## Shared Data and API Contracts

Canonical model path: `configs/interconnect/model.json`. Keys are `schema_version`, `evidence_boundary`, `assemblies`, `components`, `nets`, `interfaces`, `variants`, `design_limits`, `sources`. Components carry unique `reference`, `assembly`, `mpn`, positive `quantity`, explicit `variants`, `pins`, and mass/cost provenance. Purchased-module internal inclusion is explicit via `included_in`; it is not a separately purchased/counted zero-value part.

Requirements path: `configs/interconnect/requirements.json`; independent assembly IDs and required interface IDs are not generated from the canonical component list. Deleting an entire assembly, connector and its nets must still fail coverage validation.

Sources/prices path: `configs/interconnect/market.json`; exact MPN, currencyUSD, observed date/source URL, pricing package/minimums, quantity breaks, lifecycle and stock observation, and source-kind metadata. Numeric assumptions have a rationale and range, not a fake supplier attribution. Earlier contradictory source observations remain recorded.

Pure APIs in `experiments/interconnect_data.py`:

```python
def load_json(path): ...
def validate_model(model: dict, requirements: dict) -> dict: ...
def variant_components(model: dict, variant: str) -> list[dict]: ...
```

`validate_model` returns coverage/counts and raises ValueError on omissions, duplicates, dangling endpoints, incompatible declared domains, missing source class, implicit high-current breadboard paths, or duplicate battery/included-module accounting. Tests use explicit small fixtures as well as the complete model when available.

Pure APIs in `experiments/interconnect_economics.py`:

```python
def procurement_order(required: dict[str, int], market: dict) -> dict: ...
def variant_report(model: dict, market: dict, variant: str, units: int) -> dict: ...
def installed_mass(model: dict, variant: str) -> dict: ...
```

An order item reports required quantity, purchased quantity, spares, package, selected price break, unit/extended material cost, provenance and unquoted charges. Evaluate purchase quantities at the needed/package-rounded quantity and higher price-break thresholds when buying extra is cheaper. Reject absent required prices; estimated entries remain marked estimated and produce ranges. Installed mass uses installed quantity only, propagates low/nominal/high and source kinds, and refuses unresolved values masquerading as zero.

Analysis runner: `python -m experiments.interconnect_study --stage sourcing|schematic|breadboard|carrier --output ABSENT_DIRECTORY`. A manifest records source commit, exact command/tool versions and input/output SHA256. Source datasets are not overwritten by reports.

## Task 1: Canonical requirements, sourced market facts and cost/coverage engine

**Files:** create `configs/interconnect/requirements.json`, `configs/interconnect/market.json`, `experiments/interconnect_data.py`, `experiments/interconnect_economics.py`, `tests/test_interconnect_data.py`, `tests/test_interconnect_economics.py`; use current source facts under research/sources and raw local cache `/private/tmp/rover-interconnect-discovery` for verification. Do not edit shared registry or invent the final circuit model.

**Consumes:** approved scope,25-interface checklist, older132-reference BOM/429-pin map, later151-row inventory and source-backed price/mass observations.

**Produces:** shared pure APIs above, complete independent requirements IDs, reviewable structured fact/estimate market schema, documented model field contracts and small test fixtures. Exact actual circuit model is Task2.

- [ ] Write and run failing tests covering: deletion of a complete required connector/assembly from all declarations; dangling net endpoint; reserved voltage-domain misuse; duplicate references; battery counted once; missing cost/mass rejected; included module internals not purchased twice.
- [ ] Write and run failing economic tests covering one/five procurement,100-piece contact minimum, buying an extra price-break lot when cheaper, spares excluded from installed mass, explicit unquoted shipping and assumptions never reported as observed quotes.
- [ ] Implement the specified pure APIs and normalize sourced facts without losing contradictory/cached observations. Preserve required-versus-displayed minimum distinction.
- [ ] Run `/private/tmp/electrical-audit-venv/bin/python -m pytest tests/test_interconnect_data.py tests/test_interconnect_economics.py -q`; self-review provenance, arithmetic and failure coverage; commit only this task's files.
- [ ] Write a report including base/head commits, files, exact tests/results, concerns and recommended native-model field examples. Root generates the task diff and requests independent review.

## Task 2: Full electrical closure and native hierarchical schematic

**Files:** create `configs/interconnect/model.json`, `configs/interconnect/protocol.json`, `pcb/interconnect/` native schematic/project/libraries, `experiments/interconnect_schematic.py`, `tests/test_interconnect_schematic.py`; update market records with cited exact candidate parts as selected. Root owns shared registry updates.

**Consumes:** Task1 contracts, manufacturer primary documents/EVM schematics, approved interfaces and current design revisions. The root supplies tool paths and research on power-assembly choices.

**Produces:** a complete candidate circuit model, native hierarchical KiCad schematic, schematic netlist, readable SVG/PDF, full interface schedule, component/BOM exports and explicit limits. Source/battery/reserve pages cannot remain empty custom boxes. A documented purchasable reference assembly may instead be used with its actual MPN/ports/cost/mass boundary.

- [ ] Preregister component choices, design envelope, source revisions and circuit-review criteria in protocol before execution. Read all relevant manufacturer support requirements; retain actual unknown hardware qualifications.
- [ ] Write failing model tests proving every25 requirement has required populated ports and required custom supporting references, including power returns, temperature inputs, cell midpoint, startup bias and held Pi lifecycle supply.
- [ ] Reconcile oldREG2 removal,500mm camera FPC, compact SMA antenna/coax and current control pins. Keep physical stop energy path distinct from PWM inhibit; receiving-domain Pi buffers and shutdown-complete observation survive the intended sequence.
- [ ] Generate loadable native KiCad hierarchy and custom module symbols from exact exposed pins. Emit all custom circuit children/passives, candidate MPN/footprint, source/provenance and complete net endpoints. Explicitly annotate NC and encapsulated purchased-module internals.
- [ ] Export netlist/SVG/PDF with KiCad CLI, run ERC, inspect every sheet and check exported pin/net topology against canonical model. Any exception is a specific reviewed fact, never a blanket ERC suppression.
- [ ] Commit producing source/protocol/tests before the full runner; retain all execution results, failures and manifest. Report covering pytest commands and actual KiCad validation/execution versions. Root obtains independent spec/quality review.

## Task 3: Native breadboard layout and bounded electrical experiments

**Files:** create `breadboard/interconnect/` nativeFritzing project and bundled custom parts, `experiments/interconnect_breadboard.py`, `experiments/interconnect_electrical.py`, `tests/test_interconnect_breadboard.py`, `tests/test_interconnect_electrical.py`; result directories under `results/rover-breadboard/` after freeze.

**Consumes:** full Task2 model/netlist, source-backed board pin geometry, actual installed Fritzing version and ngspice47.

**Produces:** editable `.fzz`, exported breadboard SVG, full-system review view, numbered breadboard rows and jumpers/cable schedule, SPICE decks/logs/traces, fault/rail results and explicit supported/unsupported behavior.

- [ ] Write failing tests for end-to-end native connector/net equivalence, intentional breadboard rail breaks, no shared-potential splice used for unrelated signals, required off-board power connections and no motor/pack/charger current through breadboard contacts.
- [ ] Build the actual breadboard project using distributed open-source parts and attributed custom module graphics where required. Retain exact module pin labels, breadboard holes/rail ownership and every assembly. Validate with the Fritzing executable and export the native breadboard view.
- [ ] Write failing electrical acceptance tests for nominal rail margin, low-input/tolerance failure, bounded inrush, powered-off domain current, independent stop/reset, held versus unheld lifecycle supply, nominal versus aged reserve and manager-startup qualification. Declare case bounds and no complete radio/firmware/thermal simulation claim.
- [ ] Commit input/code/tests, then execute ngspice and lifecycle cases into a new result directory. Store decks, raw traces, stdout/stderr and manifest; plot meaningful thresholds and failed cases. Do not replace physical simulation with a diagram or metadata assertions.
- [ ] Open the full review, inspect representative wiring and case controls, and capture actual screenshots separately from SVG exports. Report native file validation, exact tests, actual versions and failures for independent review.

## Task 4: Routed carrier, complete alternative BOMs and installed mass/cost

**Files:** create `pcb/interconnect/carrier/` native board and project libraries, `experiments/interconnect_carrier.py`, `experiments/interconnect_study.py`, `tests/test_interconnect_carrier.py`, final alternative reports and manufacturing-review ZIP under `results/junction-carrier/` after input freeze.

**Consumes:** canonical model, source/market evidence, schematic topology, native footprints and Task3 electrical boundary findings.

**Produces:** a routed native KiCad junction carrier, precise interfaces/footprints, schematic-to-board reconciliation, actual DRC, fabrication exports and3-D review; full harness/carrier BOMs and one/five procurement/material/tool/labor scenarios; installed mass intervals including battery, base and enclosure once.

- [ ] Write failing tests for exact schematic/pad/net matching, all intended connections routed, board shape/holes/clearance, connector mating orientation, forbidden high-current routing, noRF/CSI substitution and native pad/trace geometry underlying claimed copper results.
- [ ] Implement and inspect the complete carrier layout. Copper only carries declared permitted loads. Keep high-current/solar/reserve islands off the carrier unless their full design/rating is represented. Run actual KiCad DRC/netlist checks; preserve failures and explicit exceptions.
- [ ] Export Gerber, drill, BOM/placement where applicable, assembly drawing and STEP/3-D review. Check output ZIP dependency closure and actual dimensions against vendor limits. No order is placed.
- [ ] Reconcile every final required BOM reference and part price/mass basis. Compute exact purchase lots and source-classified estimates for one/five units, spares, separate tools/assembly/shipping assumptions and uncertainty. Actual board area/thickness/copper and wire lengths replace generic allowances. Retain existing374g-class enclosure estimate with its CAD basis unless explicitly changed.
- [ ] Compare harness, carrier and large-junction screening on equivalent functionality; explain objective weights and conditional winners. Retain negative results if the PCB is neither cheaper nor lighter. Produce complete alternative CSV/JSON BOMs and weight breakdowns, not only interconnect subtotals.
- [ ] Commit and run the frozen study stages; verify meaningful tests and manifests, source map ownership and independent review before publication.

## Task 5: Visual review, Pages integration, final audit and MCP refresh

**Files:** `web/interconnect/` review UI and compact data, four registered notebooks and figures/screenshots, documentation builder/navigation/hierarchy/showcase records in `/private/tmp/afton72-docs`, research-mcp project allowlist and generated release catalog through its repository workflow.

**Consumes:** reviewed native artifacts/results, source commits, existing site builders, marketplace Research Workflow/Engineering Story and mcp-catalog procedures.

**Produces:** published system-organized Pages evidence, preserved historical showcase, complete source-linked review/BOM downloads, exact software usage entries, fresh deterministic MCP catalog and working search/fetch citations for the new studies.

- [ ] Read project visual recorder/Pages and Engineering Story evidence-navigation/project-showcase skills. Prepare a full-system interactive review with native drawing navigation, cost/quantity/source-kind controls, readable BOM/mass data and raw/native evidence links. It displays recorded results rather than pretending to run firmware.
- [ ] Capture actual desktop/mobile states and representative controls. Root serially amends the four notebooks/registry, source map and visuals; original scientific failures and hardware acceptance gates remain intact.
- [ ] Run lab source/hash validation, visual-audit, relevant tests and local page review. Commit reviewed lab inputs, outputs and explanations together; integrate through the repository workflow.
- [ ] Import the clean committed lab snapshot into docs, update authoritative system associations and evidence navigation, preserve all stable URLs and outgoing homepage dependencies, reconcile tool/version software table and showcase proposal, and run actual publication preflights/build.
- [ ] Publish through GitHub Pages, verify deployment and live native/report/download/interactive routes on desktop/mobile. User explicitly authorized this publication; no additional routine approval gate is needed.
- [ ] Update research-mcp exporter project allowlist to include the complete canonical JSON, requirement list, sourced market records and summary/BOM reports. Export only committed/import-pinned sources, validate freshness, repeat for byte equality and keep the old usable catalog if anything fails.
- [ ] Verify MCP search/fetch for all four new IDs, one complete BOM/component query, a connector/solar/battery interface question, evidence filters and absent/superseded controls. Citations must resolve to the new committed snapshots. Update the installed local catalog atomically and restart only its server where supported.
- [ ] Perform an independent full-goal audit against the approved spec and every user requirement, then final whole-branch review. Resolve findings with covering tests. Mark the goal complete only after native files, published pages and actual MCP results prove the full requested outcome.

## Execution ledger

Use `.superpowers/sdd/progress.md` for task state, exact base/head commits and clean review verdicts. Task briefs and reports live beside it; subagents receive only their task brief plus shared contracts/context. A report contains status, commits, changed files, exact test commands/results, concerns and artifact paths. Root does not redispatch completed tasks after compaction.
