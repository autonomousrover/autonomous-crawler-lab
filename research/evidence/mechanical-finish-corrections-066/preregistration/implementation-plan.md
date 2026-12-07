# GNSS finish audit and PCB8 corner relief implementation plan

> For bounded agent workers: execute the two reviewed tasks using the existing test-first workflow, with disjoint file ownership and start/blocker/completion check-ins. Root owns registry, source map, CI and evidence integration. Existing user approval covers these corrective changes; no new part, battery or procurement decision is made.

**Goal:** Correct the independent GNSS finished-stock contract and prepare the specific PCB8 tray head relief while preserving the original failed geometry and positive control.

**Architecture:** Keep the released stock source unchanged. Its existing finished-plan successor separates the installed GNSS extent from the starting sheet reservation. A separate explicit PCB8 successor transformation adds exactly one tray cut using the stationary mount axis and existing relative-cut helper. It is not applied to historical source or accepted into the full assembly automatically.

**Tech stack:** Existing Python standard-library descriptor and audit code. Pure tests and full builds run only through guarded GitHub-hosted CI. Native geometry later requires the pinned Python3.11.15/build123d0.13.0/OCP8.0.1.1.0 toolchain and a separately frozen admitted request.

## Global constraints

- One approved GEA352S60X6GT3500mAh standard2S pack, supplier upper body111×37×24mm; main/balance leads120/65mm; JP201open. No purchase or charging.
- Preserve native056, native065positive, all failed captures and immutable source/request refs. Native065 must not rerun.
- Local heavy admission remains denied. Use exact v0.8 dispatcher and default shared host state; no limit relaxation. No local tests/CAD/export/build/browser and no Chrome.
- Numerical gates remain unchanged. Pure descriptor checks are not clearance, strength, fabrication, physical fit or payload acceptance. Keep all original full assembly, STEP, service, manufacturing, production and loaded-platform gates open.
- Authoritative product hierarchy stays in Docs. Proposed association is evidence for capability-mobility; its bench geometry-loads and field terrain-tests gates remain pending. Do not create a parallel overlay or change the selected Lab import.

## Task1: GNSS finish and independent stock

Owner: experiments/mechanical_r2_material_plan.py only. Tests: tests/test_mechanical_r2_material_plan.py, with exact reviewed additions in gnss-finish-test.patch. Released source research/sources/mechanical-r2-materials-2026-12-05/materials.json stays unchanged.

Interface: finished_plan(source:dict)->dict remains a deepcopy transformation; audit(plan:dict,sizes:dict,tol=.002)->dict retains its existing result shape. Installed cut_mm is independently29×7.75×1.6mm; sheet_cut_mm and released stock remain29×9×1.6mm at[43,45.8], bareFR4 1.6FR4-1218NA/305×457×1.6mm. The descriptor's1.25mm edge trim, six1.549mm socket bores, nominal lower ligament1.4755mm and mounting axes[(239,174),(259,174)] remain unchanged. Never infer expected finish from the measured AABB. The pure aggregate fixture uses an explicit native-property stand-in because descriptor bounds do not subtract cuts.

- [ ] Observe hosted RED for exact reviewed assertions: finished versus stock, measured9/7.5mm rejection, reserved8/10mm rejection, sheet-edge and overlap failures, immutable stock and descriptor features.
- [ ] Implement only the finished-plan and audit contract after RED. Retain stock nesting, blank/process/quantity checks and fabrication_ready=false. Preserve malformed source as failure; do not silently shrink purchasing stock.
- [ ] Observe unchanged tests GREEN on the same hosted source pipeline and independently review source. Save exact revisions and original RED/GREEN archives.
- [ ] Later verify actual native finished geometry, feature/export dimensions and manufactured-process uncertainty before any release. No physical result is predicted here.

## Task2: PCB8 successor-only corner relief

Owner: experiments/mechanical_r2_docking.py only. Tests: tests/test_mechanical_r2_system_docking.py, exact reviewed additions in pcb8-relief-test.patch.

Interface: apply_pcb8_head_relief(design:dict)->None mutates only instances['PCB8/PCB8-tray']['cuts'] by appending one cylinder. Select exactly the mount whose screw is dock/PCB8-post0-screw; use its actual axis. At baseline the cylinder is Ø6mm at world[31,190.75], z137.8–143.9mm. Use existing st.cut and cad.round_at to store the relative datum correctly. Removing only that cut must recover the entire baseline descriptor. Preserve the cap axis[26,197.25], all unions/guides/old cuts, bearing/nut/seat, mount data, screw and contact allowances.

- [ ] Observe hosted missing-helper RED for the original-preservation and moved-datum limiting fixtures before implementation.
- [ ] Implement only the explicit successor transformation after RED; do not invoke it inside historical construction or silently adopt it in a full design. Missing or ambiguous target data fails.
- [ ] Observe unchanged pure tests GREEN and independently review. Preserve the original065 positive0.011918107088027126mm³ as immutable comparator.
- [ ] Before native execution freeze exact corrected descriptor, source/runtime hashes, nominal and approved tolerance extrema. Nominal0.25mm radial reserve is not a tolerance specification. Require one intact valid solid, unchanged screw, both seating interfaces, nut capture, residual webs/ligaments/guide roots and tool access. A valid-empty raw Common without supported separation/contact proof remains null; never relabel it zero. Complete PCB8's98mover/+120.85000025mm wired extraction in a later integrated gate.

## Hosted test and integration procedure

Root adds one guarded CI unittest suite containing the two exact test patterns. It collects both suites so their independent RED outcomes are visible in one bounded run. The CI wrapper test requires the same verified Docs environment for this command. No local test execution is permitted.

Run on the admitted GitHub host through tools/dispatch_research_history.py; its source-pinned validated phase calls unittest discovery for test_mechanical_r2_material_plan.py and test_mechanical_r2_system_docking.py together, before the existing diagnostic suites. Preserve actual source/merge/run IDs and provider ZIP hashes. Then assign disjoint production owners, review, and run full hosted GREEN. Use bounded Git-data publication and explicit-path loose local commits; never pack/fetch or stage the eight held Task5 files locally.

## Dependencies and remaining decisions

056 failure and057 correction plan inform this successor; the verified065 original PCB8 positive supplies the preserved comparison. No native066 request exists. Native corrected clearance and all manufacturing exports remain unexecuted. PV/PCB10 overlaps, PCB9 tool participation, panel STEP identity and the complete nominal/service/production/load gates remain separate outstanding work. The user chose Redcat Ascent18HSbrushed for now and supplied the manufacturer-associated assembly manual; actual donor mount and suspension geometry remain unmeasured. Keep all limitations explicit and continue the independent fixes.
