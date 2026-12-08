# Actual 056 geometry and service diagnosis

Source: immutable raw consumer commit `3c6a9e56c2b2158010849db401d04a96ad3782e5`, producer `ec3613b07d71b56f0af1f5e352ff44840919b4ca`. Paths below are in `results/mechanical-r2/056-run-01` unless stated. Read-only analysis of the committed summaries, descriptor, schedules, native properties and producer source. No CAD or project run. This scope excludes independent Common-result and STEP-reimport diagnoses.

## Material schedule

`cases/nominal-selected.json` records one material failure, `wing/GNSS-socket-strip`. Quantity, stock coverage and nesting recorded no other failures. `mechanical_r2_system_cad.build_system` passes post-Boolean native AABB widths to `mechanical_r2_material_plan.audit`, which compares against the uncut `cut_mm` at 0.002 mm. `mechanical_r2_routing` applies a [230,169.4,135] + [39,1.35,3] full-width edge cut for clearance from the adjacent frame web. It advances the low Y face from 169.5 to 170.75. Recorded native AABB [234.49999985,170.74999985,135.48199985]–[263.50000015,178.50000015,137.08200015], centroid [249,174.69420554,136.282]. The native 29 × 7.75 × 1.6 mm finished footprint follows from the relief. The stock plan preserves the 29 × 9 × 1.6 mm precursor, Fortex natural bare FR4 `1.6FR4-1218NA`, 305 × 457 × 1.6 mm sheet, allocation [43,45.8].

Proposed correction: explicit blank and finished envelope on this row, with the native audit directed at the expected finished envelope and the existing nesting/source checks still directed at the blank. The expected finished envelope must be defined independently from the measured AABB so a missing/extra relief still fails. Keep the 1.25 mm edge trim and 0.25 mm nominal web gap. Draw both datums, preserve 3.5 mm mounting bores at [(239,174),(259,174)] and six 1.549 mm NPTH socket axes at x=245/249/253, y=173/176. Verified geometry of the trimmed edge implies nominal 1.475 mm minimum material from the lower socket bore to that edge. Bench gauge thickness, edge integrity, hole pitch, interference fit and actual clearances. No stock substitution.

## Local retention and operation-scoped tooling

All bearings passed, all recorded fastener releases on the four failed motions passed, and the only raw bench-motion hit is `wing/J1303-power-wing` vs `USB-service-plug` at offset 0, 94.5216749225 mm³. The rest are the prerequisite chain. The power release carries J1303, its FR4 wing, two tails and two board pins, after both lock screws are physically withdrawn. It translates −24 mm along Y in 49 poses. The cited wing is [180,128,147.93]–[212,145.5,149.53], centroid [196,135.2888863,148.73]. The USB plug is a temporary geometric tool, not an installed object. `cad.pi` explicitly intends it only for the USB operation, while `system_cad.local_checks` constructs it in the station population and `cad.check_motions` makes it a stationary obstacle in all earlier modes. `bench_fasteners` already excludes temporary tools from screw-release live sets.

Correct by explicitly declaring tool presence by operation, keeping all installed objects in the live population and both power-wing lock-screw measurements. USB withdrawal + the observable post-prerequisite state remain tested with the tool geometry; document that attempting PWR IN release against a USB plug already inserted remains blocked. Test active temporary-tool collision, failed prerequisite propagation, missing mover, retained wing/tails/pins, and an actual USB withdrawal once the assembly prerequisites pass. The current record already resolves each later direct sweep without raw hits, but its gating state depends on corrected prerequisites.

## Installed overlaps and wired extraction

Selected clearance passed all 41 distance checks under the 2 mm criterion between distinct cassettes. The three following physical collisions involve adjacent hardware or frame/accessories, which the strict native overlap gate covers. Each overlaps at nominal; the PCB8 and PCB10 collisions are also the two *only* gating failures of the 51 integrated service checks, at zero travel. Both have zero wire-ownership/connection errors and all four mount screw approach + actual withdrawal checks pass. Motion is sampled at no more than 0.5 mm in the narrow phase. Zero-hit after the fix needs the full original stroke.

- **PCB8 contact post 0 vs PCB8 tray, 0.01191810708799 mm³.** SSCF-M3-10-A2 axis [31,190.75], head Ø5.5 × 3 at z140.682–143.682. The tray slot x26.1–67.9, y182.45–195.65 stops at z141.1 and clears the base. The west rear cap tower is x22–30, y193.25–201.25 above z141. At x=30 the head reaches y=190.75+sqrt(2.75²−1²)=193.31174, giving a small cap intersection. Integrating the circular corner above y193.25 and west of x30 from the tray cut ceiling z141.1 to 143.682 predicts the recorded volume. Native tray centroid [58.9130,162.2974,146.3580], screw centroid [31,190.75,138.9455]. Candidate fixture: measure a localized vertical notch around the *actual* head envelope at the tower corner, e.g. coaxial Ø6 nominal at [31,190.75] from z137.8 to z143.9. At y193.25 it reaches only to x29.3417, leaving >7.34 mm tower X width and clearing under a 0.25 mm radial allowance before tolerance verification. Keep the cap screw axis [26,197.25] and original tower retention; check its local screw/pocket and pad bearings and adjacent guide roots. For actual PCB8 service keep 98 movers, both mount screws [10,165.25]/[116,165.25], +Z 120.85000025 mm and the stationary docking screw installed.
- **PV plug fork vs fork-1 screw, 0.2260068354403 mm³ outside (0.2260821961723 gross).** Fork spine starts [144,139,213], [8,4,31.5], bounding right edge x=152. Head axis [154.5,143.5], z213–216, Ø5.5, head low x151.75. Nominal shank bore Ø3.5 is in the 3 mm base and ends z213.1. For the full head height the x-right upper spine invades the head radius. Only about 0.00007536 mm³ is inside the existing seat allowance. Fork/screw native centroids [147.7132,139.3650,224.4082]/[154.5,143.5,211.2635]. Candidate local cylindrical spine scallop at that axis above the z213 seat, e.g. Ø6 z213–216.2. Same nominal fastener/nut (SSCF-M3-10-A2 and HPN-M3-A2) and seating plane. Alternatively move the spine edge locally only if compression and continuity are verified. Check fork's two jaw bearing directions, positive engagement at z218/242.5, unplug draw motion and tool path, full PV lead bend, and fold/lid service. Keep bracket, roof, mast and antenna datums.
- **PCB10 tray vs frame/deck-0, 6.6488900000 mm³.** The two adjacent contact-strip support risers occupy x243.22–261.22, y108.05–117.05, z61.918–71. Tray base occupies z60–63. Tray slot x243.82–261.12, y104.25–117.45 misses 0.60 mm on the west side and 0.10 mm on the east. The secondary aperture removes 1.55 mm of the right strip in Y. Overlap exactly equals 1.082 × (0.6 × 9 + 0.1 × 7.45). The descriptor shows no intersecting guide-block envelope. Native tray and deck centroids [254.3830,114.0215,60.6818]/[153.9440,102.585998,51.0613]. Candidate enlarge only the tray aperture to x242.82–261.62 with existing y104.25–117.45 and through-thickness cut, providing a 0.4 mm nominal allowance at both riser X edges and preserving the blind AUX recess. Confirm residual web strength, tray screws, pin engagement/separation and mounts. For actual PCB10 service keep 21 movers and underside −80 mm stroke, both mount screw axes [232,113]/[274,113], stationary strip support present and both contact-strip screws present.

For the printed candidates retain the existing Prusament PETG material identities. Reissue custom schedule revisions, loaded feature drawings, cut/print dimensions and stock basis, including radii and tolerances. Existing schedule screw instances retain exact MPNs unless the owner verifies an approved replacement and updates all source and physical interface records.

## Exterior

Only `wheels` failed. Load paths, routes, fold, exterior service, panel and coverage all passed the recorded helper. 10 hits in 252 sampled poses, all tire-to-chassis. Wheel-10 steer −30° and wheel-11 steer +30° mirrored at strokes 0, +3, +6, +9, +12 mm. Volumes in that order are 0.1867753554, 2.5295939775, 7.6276595991, 13.5846215225, 17.8911291089 mm³ at each corner. No stub/upright hits. Nominal wheel axis planes x232.5, centers y50/160 and z−53, steering pivots y80/130 and z−53, tires Ø60 × 20 mm, supplying a proxy-only 11 mm wheel-to-floor lower bound.

The stock proxy body spans x70–240, y62–148, z−46..−10. Existing front voids x189–241, y61–78 and y132–149, cut through z. At the negative-Y corner, use radial x coordinate u∈[−30,30], local axial y v∈[−40,−20] and steering magnitude θ∈[0,30°]. At the failing steering sign y=80−u sinθ+v cosθ, while x=232.5+u cosθ+v sinθ. For in-chassis y≥62, x=232.5+(u+(y−80)sinθ)/cosθ≥187.46668 at the steer stop. At that sign y≤77.67949, establishing reach west of the 189 lip while within the cut's Y range. The opposite steering sign mirrors which side in X the tire approaches, with the positive-X body edge already inside the cut to x241. The other front corner is the mirror around y105. First proxy candidate extends existing front plane to x187 and keeps x241, both Y ranges and full vertical thickness. This is ~0.47 mm nominal lateral clearance at the implicated boundary. Verify continuous tolerance envelope and local host web around adapter x185 and its passages before choosing a production geometry. The proposed x187 line enters the lateral range of the x185 anchor pocket, so a shaped corner relief that stays away from the nut/access/rail interfaces may be required; no supplier chassis can be declared fit on this proxy evidence. Obtain measured donor geometry, hardware identity and drawings before selecting stock or specifying a real cut. At minimum reconstruct both wheel/stub/upright sets and the chassis with adapter/nut/tool context and replay 252 poses, including tolerance and around the extremes. Do not reduce required steering or stroke.

## Integrated service and maintenance interpretation

The integrated checks include assembled static keepouts, floor-to-rack separation, 19-item pack isolation and complete battery lead motion, unplug/roof removal, receiver isolation, and 14 field cassettes. The 63 failed rows out of 156 local-with-neighbors checks are simultaneous installed-pose maintenance prisms. `system_cad.service` records them independently of the 51 gating cases. An installed-pose hit indicates a sequencing or access restriction. These regions include full internal route solids, integral supports and neighboring fixtures. Per-cassette bench work is permitted only after independent wired extraction and a valid service sequence. Connector holders and controls remain with the passive interconnect core (1,855 labels) until bench depinning/inspection. Their obstruction aliases must remain present and do not independently warrant recutting hardware. Full table follows from source records below.

## Fixture ordering and acceptance

1. Reproduce each scoped record in an isolated fixture under the original 1e-6 mm³ strict native test. Check valid one-solid results for the raw-contact geometry and neighbor regressions, without conflating unrelated invalid Boolean or STEP panel omissions.
2. Apply one evidence-derived correction at a time. Recheck both sides of each mating pair, positive bearing and final screw release, complete carried population and wire boundaries. Dense samples or an envelope around previously zero-travel collisions must include installed pose. Compare original plus proposed wheel profiles at the symmetric extremes and neighboring samples.
3. Run stock and build audit with expected finished envelopes and independently reserved blanks. Reissue dimensions, local drawings, purchased fastener identities, stock and custom cut schedule together for any accepted revision.
4. Before a registered successor, verify the 2 mm cassette criterion, strict native pair validity, 520 reference / 3402 required native-label reconciliation (no omitted component), full wire/leads, 3500 mAh GEA352 pack count one and JP201 open. Preserve roof attitude, mast/antenna intent and disabled charging. Actual 056 remains unchanged; this diagnosis does not open Task 5.

## Exact failure records

Full source records with all obstacle IDs and overlap volumes, region datums, all failing PCB9 motion populations, all failing lift movers, actual screw/tool details and wheel-hit rows are in [failure-inventory.json](geometry-service-failures.json).

Failed local-with-neighbors prisms by station: PCB2 1, PCB8 4, PCB9 3, PCB10 1, PCB11 2, GNSS 2, ESC 3, stop 4, battery 5, J1500 3, J1503 3, J1506 3, J1509 2, J1512 3, J1515 3, J1518 3, J1521 3, J1524 3, J1527 3, J1530 3, J1533 2, J1536 1, J1539 3.

| Failed operation | Obstacle count |
| --- | ---: |
| PCB2/J1105 service | 3 |
| PCB8/bank-cap00-screw-driver | 1 |
| PCB8/bank-cap01-screw-driver | 1 |
| PCB8/bank-cap10-screw-driver | 1 |
| PCB8/bank-cap11-screw-driver | 1 |
| PCB9/power unplug | 2 |
| PCB9/CSI latch | 3 |
| PCB9/J1403 USB service | 2 |
| PCB10/J1116-mate withdrawal | 3 |
| PCB11/J1401 unplug | 1 |
| PCB11/J1402 unplug | 1 |
| GNSS/GNSS-tray1-screw-driver | 1 |
| GNSS/SMA withdrawal | 2 |
| ESC/esc-bridge0-screw-driver | 1 |
| ESC/J1112 unplug | 2 |
| ESC/J1115 unplug | 4 |
| stop/A22-01-11 terminal driver | 6 |
| stop/A22-0111 terminal driver | 5 |
| stop/SW704-11 terminal driver | 5 |
| stop/SW70411 terminal driver | 2 |
| battery/battery-bridge00-screw-driver | 1 |
| battery/battery-bridge01-screw-driver | 1 |
| battery/battery-bridge10-screw-driver | 1 |
| battery/battery-bridge11-screw-driver | 1 |
| battery/pack extraction | 5 |
| J1500/J1500-clip0-screw-driver | 1 |
| J1500/J1500-clip1-screw-driver | 2 |
| J1500/J1500 unplug | 12 |
| J1503/J1503-clip0-screw-driver | 4 |
| J1503/J1503-clip1-screw-driver | 2 |
| J1503/J1503 unplug | 20 |
| J1506/J1506-clip0-screw-driver | 2 |
| J1506/J1506-clip1-screw-driver | 1 |
| J1506/J1506 unplug | 20 |
| J1509/J1509-clip0-screw-driver | 4 |
| J1509/J1509 unplug | 16 |
| J1512/J1512-clip0-screw-driver | 6 |
| J1512/J1512-clip1-screw-driver | 5 |
| J1512/J1512 unplug | 17 |
| J1515/J1515-clip0-screw-driver | 6 |
| J1515/J1515-clip1-screw-driver | 4 |
| J1515/J1515 unplug | 36 |
| J1518/J1518-clip0-screw-driver | 5 |
| J1518/J1518-clip1-screw-driver | 2 |
| J1518/J1518 unplug | 17 |
| J1521/J1521-clip0-screw-driver | 7 |
| J1521/J1521-clip1-screw-driver | 1 |
| J1521/J1521 unplug | 12 |
| J1524/J1524-clip0-screw-driver | 1 |
| J1524/J1524-clip1-screw-driver | 5 |
| J1524/J1524 unplug | 35 |
| J1527/J1527-clip0-screw-driver | 8 |
| J1527/J1527-clip1-screw-driver | 4 |
| J1527/J1527 unplug | 26 |
| J1530/J1530-clip0-screw-driver | 3 |
| J1530/J1530-clip1-screw-driver | 2 |
| J1530/J1530 unplug | 11 |
| J1533/J1533-clip0-screw-driver | 2 |
| J1533/J1533 unplug | 11 |
| J1536/J1536 unplug | 3 |
| J1539/J1539-clip0-screw-driver | 1 |
| J1539/J1539-clip1-screw-driver | 1 |
| J1539/J1539 unplug | 1 |
