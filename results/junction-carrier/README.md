# Stage 046 passive junction and whole-rover comparison

The current release is [run 04](run-04/decision.md), produced by `a17ae183801a93fada0ef4f8dd2c4c93501e88ad` and committed in `fefb82b13acd6bc68d51278d8bb021b19b917223`. The routed subset has 13 keyed headers, 44 soldered wire lands and 33 routed nets. Both complete alternatives retain the fourteenth raw-pack thermistor junction off board. Native RF, CSI and higher-current power paths stay external.

| Evidence | Location |
|---|---|
| Finished drawings, manufacturing data, native project and vendored footprint dependencies | [Manufacturing review ZIP](run-04/junction-manufacturing-review.zip) |
| Fabrication plots, drills and job data | [Fabrication ZIP](run-04/junction-fabrication.zip) |
| Whole-rover BOM, procurement and mass | [Harness](run-04/harness/complete-bom.csv) and [carrier](run-04/carrier/complete-bom.csv), with adjacent one/five order files, cut lists and mass breakdowns |
| Material, labor, replacement pack and large connector results | [Decision](run-04/decision.md), [full comparison](run-04/comparison.json), [result figure](run-04/cost-comparison.png) and [50-position assignment](run-04/large-junction-pinout.csv) |
| Native DRC, all pads, mating and assembly | [DRC](run-04/review/drc.json), [native measurements](run-04/review/native-board.json), [wire assignments](run-04/review/header-land-wire-assignments.csv), [assembly drawing](run-04/review/assembly-top.svg) and [3D review](run-04/review/junction-3d.png) |
| Frozen inputs, commands, output hashes and timestamps | [Run manifest](run-04/manifest.json) and [routing session](routing-03/manifest.json) |

All 96 electrical pad numbers and net names directly match the accepted 20-sheet system carrier XML, the standalone junction XML and the routed PCB, including eight intentional opens. KiCad 10.0.8 reported zero DRC violations, zero unconnected items and zero parity findings on both the original and independently packaged project. The seven X2 plots have positive copper/legend and negative mask polarity. The profile centerline is 94 × 66 mm. KiCad's job bounding box of 94.05 × 66.05 mm includes the 0.05 mm outline stroke. Stock connector tabs use 13 nonplated locating holes, four separate 2.7 mm drills accept M2.5 mounts, and the plated set has 52 header pins, 44 solder lands and 11 vias. The board-only STEP and native render omit the unavailable right-angle connector bodies. The footprint's 2D body and mating orientation remain available.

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
| run-04 | Full final run. The two ZIPs were reopened and verified against their internal hashes. All 61 frozen input and 76 output hashes matched the corresponding committed Git blobs. |
