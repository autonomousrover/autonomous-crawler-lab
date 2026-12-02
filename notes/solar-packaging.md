# Solar payload packaging: frozen CAD evidence

The expanded custom enclosure carries **886.01 g nominal / 1,031.40 g high-sensitivity payload with P126**, or **1,003.78 / 1,160.08 g with P105**. Neither expanded case passes all represented geometry checks. These masses are substantial relative to the assumed 600 g glider used elsewhere; they are modeled allocations, not weighed hardware or a payload rating.

The complete [component inventory CSV](../configs/solar/inventory.csv) and [inventory with source/manual links](../configs/solar/inventory.json) identify every mass row. Quantities are informational: mass fields are row totals. The primary payload inventory is 474.43 g before printing; P105 replaces the 79 g P126 row with the mutually exclusive 188 g alternative. The native base, lid, tray, panel supports and chassis mounts add their material volume × 1.27 g/cm³ once. No generic enclosure allowance is added. Printed mass stays fixed in the high case; the high column varies the inventory allocations and is not a confidence interval.

| Frozen case | Shell mm | Printed g | Nominal payload g | High payload g | Hard / keepout |
|---|---|---:|---:|---:|---|
| Old-box control, P126 | 125 × 90 × 70 | 161.19 | 635.62 | 781.02 | fail / fail |
| Expanded custom, P126 | 190 × 130 × 100 | 411.58 | 886.01 | 1,031.40 | fail / fail |
| Old-box control, P105 | 125 × 90 × 70 | 161.19 | 744.62 | 900.92 | fail / fail |
| Expanded custom, P105 | 190 × 130 × 100 | 420.35 | 1,003.78 | 1,160.08 | fail / fail |

All four cases and their original failures remain in the [executed summary](../results/solar-packaging/summary.json). The [interactive CAD viewer](../web/solar/cad.html) switches cases, exposes internal levels, explodes the assembly and inspects individual native printed solids, the supplier panel and component envelopes. Each case directory contains the native assembly STEP, GLB, printable STEP/STL, coordinate metadata, tessellation, top dimensions and report. The viewer reads the executed STEP-derived tessellation; direct STEP/GLB downloads support independent inspection.

## What the geometry establishes

The old-box control has nine containment failures, nine reported printed-material intersections and three keepout failures for each panel; P105 adds two panel/antenna-envelope conflicts. The expanded enclosure contains every internal hard envelope, but the GNSS SMA service zone overlaps the ESP32 envelope. This is a genuine conflict between the declared proxy volumes, not an electrical or RF qualification result. P105 additionally conflicts with the antenna housing and retained full-length coax coil, and its widened first support intersects the coil by 1,120 mm³. No layout was moved after execution to obtain a pass.

The enclosure and shelves are larger than the unmeasured mounting space. The provisional Redcat Ascent18 HS baseline is 218 × 130 × 114 mm, wheelbase 155 mm and tire diameter 60 mm. Those external dimensions establish neither roof fit nor a load-bearing attachment. The 80 × 40 × 25 mm battery, corrected 70 × 40 × 35 mm upright capacitor bank and finished electronics boards remain assembly allocations. Protected power-path topology does not establish a routed board, fuse/current rating, safe battery charging or BQ33100 cold-start bias.

## Native panel geometry and boolean audit

Supplier STEP files were retained without scaling or deriving panel mass from homogeneous geometry. P126's raw full-source bounds are 112 × 9.85 × 363.805 mm: its panel body has the published 136 × 112 mm footprint and 1.6 + 1.5 mm laminate/backplate thickness, while the straight lead and connector extend the complete native model. P105's full-source bounds are 148 × 288 × 9.75 mm; its main native body solid is 223 × 148 × 3.0 mm versus the datasheet's 3.6 mm thickness. Lead routing, strain relief and revision-specific thickness remain unresolved. The entire 79/188 g manufacturer panel-plus-lead mass is allocated at the body center; its actual internal/cable mass distribution is unknown.

An independent post-run diagnostic found unreliable **compound-level intersections** for the native panel. It used the same pinned tools and frozen poses, rejected solid pairs without strictly positive AABB overlap, then intersected the remaining individual supplier solids with each printed support/mount. This did not change the executed report, source, protocol, collision geometry or mass handoff.

| Expanded native-panel check | Frozen compound intersection mm³ | Independent per-solid result |
|---|---:|---|
| P126 support 1 | 2,620.997703 | zero; no AABB-overlapping native solid |
| P126 support 2 | 2,128.344585 | zero; no AABB-overlapping native solid |
| P126 chassis mount 1 | 0.182534 | zero; no AABB-overlapping native solid |
| P105 support 2 | 0 | two AABB candidates; positive intersections totaling 64.339818 mm³ |

The P126 compound operation even returned material outside the panel's own Z bounds, so its three reported panel/print failures are not reliable evidence of physical penetration. The P105 support-2 diagnostic exposes an additional junction/support conflict missed by the compound operation. Independent per-solid checks also found positive native-panel intersections with both P105 antenna proxies: the main body solid alone intersects the housing by 2,288.794250 mm³ and the coil by 1,960 mm³. A sum across supplier solids can double-count nested material; it establishes positive interference, not a unique overlap volume. Both false positives and false negatives prevent treating this native-compound checker as an installation validator. The retained GNSS service conflict and independently confirmed P105 panel/antenna conflicts prevent a fit claim.

## Physics handoff and audit

The nominal expanded P126 CG is **[−2.42, +5.44, +66.99] mm** in the assumed chassis frame; its high-mass CG is [−1.48, +3.76, +65.82] mm. P105 gives **[−1.47, +4.83, +73.60] mm** nominal and [−0.67, +3.36, +72.21] mm high. Higher total mass does not necessarily raise the CG because each group's high allocation changes independently.

The assumed CAD chassis origin is [95, 65, −10] mm with +X forward, +Y left and +Z up. Shell-bottom world height is assumed 65 mm and chassis-origin world height 55 mm. These are modeling poses, not measurements. Nominal payload CG world heights are therefore approximately 122.0 mm for P126 and 128.6 mm for P105. The control cases retain the same frozen placement frame for comparison.

Each [P126 handoff](../results/solar-packaging/expanded-solar-custom-P126/payload-for-physics.json) and [P105 handoff](../results/solar-packaging/expanded-solar-custom-P105/payload-for-physics.json) includes group row masses, separate nominal/high weighted CG, full symmetric inertia tensors and 64/48 separate collision boxes. Walls, floor, lid, tray/ledges, flange/shelf overhangs, supports, mounts, component envelopes and individual native panel solids are represented; the entire assembly airspace is not filled by one cube. Wall openings and slots remain conservatively filled in the collision approximation. Inertia is an explicit group-cuboid approximation with parallel-axis aggregation, including native printed centers; it is not measured inertia or exact hollow-shell inertia.

The post-run audit verified all **70 output hashes and byte counts**, component mass sums, nominal/high weighted CG, independently recomputed inertia tensors with positive eigenvalues, nonempty native mesh vertices/triangles and GLB headers. It does not validate real-world weight, loading, hill-climb capability or collision calibration. Appropriate synthetic CAD and mass tests passed before execution; actual vehicle sweeps, mounting loads, cooling, RF/EMC, optical visibility and cable bend limits remain open.

## Reproducibility

Executed source snapshot: `2d35f048e26a71109bb91038ed5b1433399c5ac6`. Tools: Python **3.11.15**, build123d **0.13.0**, cadquery-ocp-novtk **8.0.1.1.0**. The [run manifest](../results/solar-packaging/run-manifest.json) hashes every input and exported artifact. Manifest SHA-256: `02eb281d7c8acf5b2b8bd9f9cff1e117d8d336c5b1645673b7b3405c2e748aa7`; summary SHA-256: `9dde9a72289e6c305d4afe72dec9274f172f07a6c46d966a34c3dd5c54516100`.

Native source hashes: P126 `a6aee577dab9c66c5f679ad6f324bc2c45dc0b6d53e6f80dd59b7176f5d505b9`; P105 `831f743c6b58e2dfcb87ec837bc5c392923fef8a57a83069d96f4c5d32b19fe9`. The earlier source-byte preflight failure is preserved separately under `research/execution-failures`; it did not produce a substitute successful result. Browser captures are separate publication evidence and do not alter this run.
