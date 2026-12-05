# Stage 046 passive junction and whole-rover comparison

The current release is [run 05](run-05/decision.md), produced by `a019ecfc63d7610c69892f09fd2868c2f7ef4444` and committed in `7b2b2dc330a766b7015ed6d812951b0448888e19`. The routed subset has 13 keyed headers, 44 soldered wire lands and 33 routed nets. Both complete alternatives retain the fourteenth raw-pack thermistor junction off board. Native RF, CSI and higher-current power paths stay external.

For five rovers, the harness needs 63.175 m of Alpha 3050 BK005 and buys three 30.48 m spools for $224.55. The carrier needs 58.775 m and buys two for $149.70. The avoided $74.85 spool drives the $36.13 saving under the conditional JLCPCB offer. With enough wire already on hand for either fleet, the carrier costs $38.72 more in additional cash, holding every other purchase fixed.

The 24 AWG wire has a nominal insulation diameter of 0.056 ± 0.002 in. Molex specifies 0.056–0.073 in for the 64016-0201 tool with the selected 43030-0007 and 43031-0007 terminals. The nominal diameter meets the lower limit and the 0.054 in tolerance endpoint falls below it. Verify lot diameter and crimp retention for both designs before assembly. A substitute requires a fresh procurement and mass comparison. [Alpha Wire 3050 construction](https://www.alphawire.com/products/wire/hook-up-wire/premium/3050?popup=pdf) · [Molex tooling specification, page 2](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/applicationtoolingspecificationpdf/640/64016/ATS-640160201-001.pdf#page=2) · [Wire order and fit evidence](../../research/sources/interconnect-2026-12-04/wire-purchase-and-crimp-fit.json)

| Evidence | Location |
|---|---|
| Finished drawings, manufacturing data, native project and vendored footprint dependencies | [Manufacturing review ZIP](run-05/junction-manufacturing-review.zip) |
| Fabrication plots, drills and job data | [Fabrication ZIP](run-05/junction-fabrication.zip) |
| Whole-rover BOM, procurement and mass | [Harness](run-05/harness/complete-bom.csv) and [carrier](run-05/carrier/complete-bom.csv), with adjacent one/five order files, cut lists and mass breakdowns |
| Material, labor, replacement pack and large connector results | [Decision](run-05/decision.md), [full comparison](run-05/comparison.json), [result figure](run-05/cost-comparison.png) and [50-position assignment](run-05/large-junction-pinout.csv) |
| Native DRC, all pads, mating and assembly | [DRC](run-05/review/drc.json), [native measurements](run-05/review/native-board.json), [wire assignments](run-05/review/header-land-wire-assignments.csv), [assembly drawing](run-05/review/assembly-top.svg) and [3D review](run-05/review/junction-3d.png) |
| Frozen inputs, commands, output hashes and timestamps | [Run manifest](run-05/manifest.json) and [routing session](routing-03/manifest.json) |

All 96 electrical pad numbers and net names directly match the accepted 20-sheet system carrier XML, the standalone junction XML and the routed PCB, including eight intentional opens. KiCad 10.0.8 reported zero DRC violations, zero unconnected items and zero parity findings on both the original and independently packaged project. The seven X2 plots have positive copper/legend and negative mask polarity. The profile centerline is 94 × 66 mm. KiCad's job bounding box of 94.05 × 66.05 mm includes the 0.05 mm outline stroke. Stock connector tabs use 13 nonplated locating holes, four separate 2.7 mm drills accept M2.5 mounts, and the plated set has 52 header pins, 44 solder lands and 11 vias. The board-only STEP and native render omit the unavailable right-angle connector bodies. The footprint's 2D body and mating orientation remain available.

The current assembly BOM and placement feed each list exactly 13 headers. The 44 lands belong to the board material JUNCTION-046-94X66, which is procured once per rover. Four 12 mm brass Würth 970120144 standoffs elevate the board underside 12 mm, its upper face 13.6 mm and the screw-head tops 16.1 mm above the upper tray face. Eight Bossard 1422103 M2.5 × 6 mm screws engage 4.4 mm through the 1.6 mm board and 4.0 mm through the 2 mm tray. With 6 mm threaded depth at each end, opposing tips clear by 3.6 mm. The revised elevation requires a separate enclosure, connector-body and cable-sweep fit check. [Assembly reconciliation](run-05/review/assembly-reconciliation.json) · [Sources and procurement basis](../../pcb/interconnect/carrier/junction-mount.json)

The 3D render, assembly drawing and both copper-side plots were inspected visually. The scientific result figure and the KiCad ray render are available. The separate actual viewer screenshot, its hash and capture provenance are pending in Task 5. The carrier does not establish electrical or whole-vehicle acceptance.

## Retained attempt history

| Attempt | Disposition |
|---|---|
| routing-01 | Native geometry saved, DSN generation stopped on an unavailable default-net-class API. |
| routing-02 and check-01 | Router completed, first KiCad check found 11 layout and 15 parity findings. Corner holes interfered with mating footprints and metadata needed reconciliation. |
| routing-03 and check-02 | Corrected mounting geometry and fields, actual routing completed. DRC/parity and unrouted counts were all zero. The first width reading included the outline stroke. |
| check-03 | Explicit stackup passed DRC. The secondary inspector needed the required no-inference argument for the finished contour. |
| run-01 | Source audit rejected unversioned editor preferences before CAD export. |
| run-02 | Complete native plots, drills and STEP, then an absent display wrapper stopped the optional render. |
| run-03 | Full export and comparison, retained prior to final rounded line-item reconciliation and return-current screen. |
| run-04 | Full release retained for review history. It used an incompatible opposing screw stack, included integral wire lands in its assembly feeds, and retained an obsolete native material field. |
| run-05 | Corrected mount and order lots, current board identity and exactly 13 native BOM/placement headers. Both ZIPs reopened with all internal hashes verified. All 63 frozen input and 77 output hashes matched the corresponding committed Git blobs. |
