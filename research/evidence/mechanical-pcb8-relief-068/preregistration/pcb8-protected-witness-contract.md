# PCB8 protected material and bearing witnesses

Private input for the proposed two-arm nominal PCB8 relief fixture. These are expected nominal geometric values calculated from the immutable 056 descriptors. No CAD, tests or experiments were run. No cut or acceptance has been adopted. All coordinates are installed world XYZ in millimetres. The [machine-readable companion](pcb8-protected-witness-contract.json) records individual hashes, two real subsystem mount axes per function, oracles, unrounded band volumes, probe IDs and tolerances.

## Inputs and scope

- `configs/mechanical-r2/system-placement-056-freeze.json` SHA-256 `639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0`. The placement is [15,138.25,138]; tray origin is [6,136.25,138]. Each child primitive is relative to its owning shape, including holes in collar tabs. Resolve nested transforms before evaluating features.
- `mechanical_r2_cad.mount/bank/tower` (`4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d`) defines the board bosses, base, cap feet/towers, bore, rectangular side-entry nut slot and thin bus-shield locating rails. `mechanical_r2_study.fasten` (`a7f35426a7fbbed4a4884e2a4b4597e9e994a39c733ed149f1f63483844b9816`) supplies the original M3 head and deck supports. `mechanical_r2_docking.carrier/apply_pcb8_head_relief` (`21f34b772f6856ce6ff0702e3ef495ef18b2655667562578e2146d9f614a0987`) supplies the dock aperture, risers and successor tool.
- Use the retained 065 original positive of **0.011918107088027126 mm³**, original receipt hashes and same ordered pair [PCB8/PCB8-tray, dock/PCB8-post0-screw], occurrence 0. No original pair rerun. Build the nominal Ø6 and adverse Ø5 arms on independently cloned operands. Both tools have centre [31,190.75] and z137.8–143.9. Preserve fresh native ownership/properties, original fixture and unmodified allowances in both arms. Hashes of the working private plan and the archival receipts are in the JSON. Pair separation certification is a separate responsibility.

## Complete retained tower section

The nearest cap axis is [26,197.25]. Tray union 6 is the foot, x22–30, y193.25–201.25, z138–141. Union 7 continues the same XY footprint to z180.5. The main plate ends at y194.25. Cut 20 removes x26.1–67.9 and y182.45–195.65 to z141.1. The foot and main plate still share the full volume [22,193.25,138] + [4.1,1,3], **12.3 mm³**. The 0.6 × 0.4 mm core probe begins inside that junction and extends continuously across all subsequent levels. This supported junction is distinct from the full horizontal tower area.

| Open Z interval | Derivation inside 8 × 8 footprint | Ø6 area mm² | Ø5 area mm² |
|---|---|---:|---:|
| 138–141.1 | foot minus C20 rectangle | 54.640000000 | 54.640000000 |
| 141.1–143.9 | 8x8 corner minus actual circular segment only on Ø6 | 63.880785203 | 64.000000000 |
| 143.9–172.5 | full square | 64.000000000 | 64.000000000 |
| 172.5–174.2 | square minus Ø3.6 bore | 53.821239802 | 53.821239802 |
| 174.2–176.5 | square minus clipped C13 rectangle; Ø3.6 void wholly inside | 27.080000000 | 27.080000000 |
| 176.5–180.5 | square minus Ø3.6 bore | 53.821239802 | 53.821239802 |

For z138–141.1, the old slot already takes a 3.9 × 2.4 corner from the 64 mm² square. The Ø6 tool lies wholly within the old slot XY at these heights. Above z141.1 up to z143.9 it can touch only union 7. Its intersection with the square starts where y193.25 cuts the circle at x29.3416876. With u = 31 − x, the removed area is the integral of sqrt(9 − u²) − 2.5 over u = 1 to sqrt(2.75), or 0.1192147966684 mm². The sole predicted tray-volume loss is **0.33380143067155 mm³** over 2.8 mm. The smaller tool cannot reach the corner at radius sqrt(1² + 2.5²) = 2.6925824 mm, so its predicted loss is zero. The Ø5 arm must still independently return the original-type positive screw collision.

Cut 12 is an Ø3.6 bore above z172.5. The 7.2 × 5.2 side-entry slot C13 begins at x21.9, outside the tower's x22 face. It clips 7.1 × 5.2 out of the tower, contains the entire bore section at these heights, and is intentionally open on the west. The smallest modeled horizontal material section in the named tower is **27.08 mm²** throughout z174.2–176.5. Its east wall is 0.90 mm wide at the slot and the two Y flanges are each 1.40 mm. Above and below these heights the bore-only area is 64 − π·1.8². Treat all thicknesses as geometric observations. No structural safety factor, pull-out strength, minimum strength section in arbitrary orientations or finished PETG property follows from them.

**Native coverage needed.** Clip the actual output tray to the entire footprint and each axial band, preserving any disconnected pieces, holes or extra material. Independently construct the expected band sets from the frozen dimensions above, not by calling the successor again. Require each directed set difference (missing and additional material) to be valid and no greater than 1e−6 mm³. Retain the numerical values, total area/volume, validity, component count and source/body hashes. Equal volumes alone can conceal replacement of material elsewhere in the section. Compare expected footprints/loops, including the C-shaped side-slot section, to actual native boundaries. Verify all actual Z breakpoints and that all nonhorizontal side boundaries within each band are vertical planes or cylinders parallel to Z. If proven, a directed band-volume residual ε bounds the constant cross-section error by ε divided by the band height. If unexpected topology, a tilted/tapered boundary, an unresolved breakpoint or a disconnected slice appears, retain the failure and leave the full minimum open. Finite sample slices or the boxes below cannot certify the full minimum. Check the common footprint on each band transition and continuity into the named base overlap. Keep losses outside the intended corner independently bounded, for example against the immutable original volume and a complete expected delta region. Preserve nonempty actual topology, valid single connected tray, COM, mass properties and unchanged solid-state evidence.

## Finite solid and void controls

Each row is a closed test box in the native tray's world frame. U and C IDs refer to indices in its frozen `union` and `cuts` arrays. The guard has **four** locating rails, U14–17, rather than an unspecified nearby “fin.” Their full sources and footprints remain unchanged. The four inset rail strips straddle z141, so they test both the 3 mm plate and the attached guide root. The remote rear cap and board-mount annulus check distinct features. No wiring-retention record is attributed to this notch.

| Probe | World lower XYZ | Size mm | Volume mm³ | Expected |
|---|---|---|---:|---|
| foot-base-complete-overlap | 22, 193.25, 138 | 4.1 × 1 × 3 | 12.3 | full material in both native trays |
| continuous-core | 23.7, 193.75, 138.1 | 0.6 × 0.4 × 42.3 | 10.152 | full material in both native trays |
| corner-removed-control | 29.94, 193.255, 142 | 0.05 × 0.025 × 0.4 | 0.0005 | void Ø6; full material Ø5; full material in actual screw head for both |
| corner-preserved-control | 29.1, 193.26, 142 | 0.1 × 0.1 × 0.5 | 0.005 | full material in both native trays |
| legacy-base-slot | 29, 193.35, 139 | 0.5 × 0.5 × 0.5 | 0.125 | void in both native trays |
| shaft-void | 25.8, 197.05, 178 | 0.4 × 0.4 × 0.5 | 0.08 | void in both native trays |
| side-slot-void | 22.2, 196.75, 175 | 0.5 × 1 × 0.5 | 0.25 | void in both native trays |
| far-cap-foot | 72, 194.1, 140.5 | 1 × 1 × 1 | 1 | full material in both native trays |
| boss-annulus | 20.7, 188.65, 145.7 | 0.2 × 0.2 × 0.5 | 0.02 | full material in both native trays |
| bus-guard-root-U14 | 21.25, 147.5, 140.75 | 0.5 × 30.5 × 0.5 | 7.625 | full material in both native trays |
| bus-guard-root-U15 | 104.25, 147.5, 140.75 | 0.5 × 30.5 × 0.5 | 7.625 | full material in both native trays |
| bus-guard-root-U16 | 22.25, 146.5, 140.75 | 81.5 × 0.5 × 0.5 | 20.375 | full material in both native trays |
| bus-guard-root-U17 | 22.25, 178.5, 140.75 | 81.5 × 0.5 × 0.5 | 20.375 | full material in both native trays |

The candidate-only corner-control box is entirely in the 5.5 mm screw head: maximum radius ≤sqrt(1.06² + 2.53²) = 2.7431 mm and minimum radius exceeds 2.5 mm. The original U7 fills it above the old slot. The cylinder Ø6 removes it. Test the same probe independently against the actual screw head and both trays. The adjacent preserved box has minimum radius sqrt(1.80² + 2.51²) >3 mm. These two checks distinguish loss at the intended corner from general overcut. The legacy shaft/side-slot boxes are tested against the tray operand in isolation. An installed fastener may occupy its designed void.

Require solid witness Common volume within 1e−6 mm³ of the entire declared box, and greater than the 1e−7 mm³ positive witness threshold. For these interior voids require a coherent valid empty Common with the actual owner. A nonempty topology with a small measured volume fails that void check. For solids require full containment, the expected full volume and a directed missing-material check. Record a merely numerical agreement as approximate if full containment cannot be established. A null Boolean, invalid result or unexplained missing volume supplies no evidence. Check actual geometry and bounds of every witness primitive, identity of the tested operand and placement. Keep evidence of the stated native checks distinct from the analytic predictions, even if limiting a collector's resource budget requires deferring some checks.

## Actual opposed faces and bearing controls

At each row use a 0.20 × 0.20 mm XY square beginning at the listed XY. The lower mate must contain the whole square from z−0.06 to z−0.01; the upper mate must contain it from z+0.01 to z+0.06 (**0.002 mm³** per inset). The insets alone do not prove coplanarity. On the real opposing faces require planar coverage of the full square and separation ≤1e−6 mm along Z, using the source seat Z as a separately checked datum. Virtually translate the upper mate −0.02 mm in Z in an isolated bearing check; restrict the intersection to the square and z±0.03. Nominal overlap is **0.0008 mm³**. Require its measured volume within 1e−6 mm³ and strictly above 1e−7 mm³. Record the installed state, direction, displacement, local clipping shape, identity/placement and before/after state. Keep these virtual perturbations out of the two actual pair-contact arms. No new fastener allowance is introduced.

| Interface | World lower XY | Seat Z | Lower native mate | Upper native mate |
|---|---|---:|---|---|
| cap-nut-ceiling | 27.9, 197.15 | 176.5 | PCB8/bank-cap01-nut | PCB8/PCB8-tray |
| tower-tab | 27.9, 197.15 | 180.5 | PCB8/PCB8-tray | PCB8/upper-collar |
| cap-screw-seat | 27.9, 197.15 | 183.5 | PCB8/upper-collar | PCB8/bank-cap01-screw |
| board-boss-seat | 20.7, 188.65 | 146.4 | PCB8/PCB8-tray | PCB8/PCB8 |
| dock-head-seat | 33, 190.65 | 140.682 | dock/PCB8-strip | dock/PCB8-post0-screw |
| dock-strip-riser | 33, 190.65 | 139.082 | frame/deck-2 | dock/PCB8-strip |
| dock-nut-shoulder | 33, 190.65 | 136.082 | dock/PCB8-post0-nut | frame/deck-2 |
| frame-tray-seat-0 | 12.3, 165.15 | 141 | PCB8/PCB8-tray | frame/PCB8-0-screw |
| frame-riser-support-0 | 12.3, 165.15 | 138 | frame/deck-2 | PCB8/PCB8-tray |
| frame-tray-seat-1 | 118.3, 165.15 | 141 | PCB8/PCB8-tray | frame/PCB8-1-screw |
| frame-riser-support-1 | 118.3, 165.15 | 138 | frame/deck-2 | PCB8/PCB8-tray |

- For the cap stack the common sample is 1.9–2.103 mm radially from the axis. It clears the Ø3.6 shaft bore, lies inside the actual Ø4.5 head and inside the guaranteed inscribed Ø5 hex. The nut top meets the tower ceiling at 176.5, the tower top meets the rear original tab of `PCB8/upper-collar` (its U1) at 180.5, and the screw head seats **on that tab** at 183.5. The hex nut is **5 mm across flats** with a modeled circumdiameter of 5.7735027 mm. The only original cap-screw allowance identified is its thread proxy with the nut. Do not invent a screw-to-tray head seat.
- The separate PCB board boss U1 is centered [18.5,188.75], outer R3, shaft R1.8. The selected patch lies inside the boss and the actual board beyond its Ø2.9 hole. Its Z plane is 146.4.
- The dock's M3 head bears directly on the original strip at 140.682, the strip underside lands on the deck riser at 139.082, and the nut top touches the pocket ceiling at 136.082. The sample is 2.0–2.203 mm radial, between the R1.75 bore and R2.75 head. PCB8's own carrier mounts are at [10,165.25] and [116,165.25]; the 2.30–2.502 mm radial patches fit between the tray's R2.1 bore and the R2.75 heads. The unmodified second dock mount at [63,190.75] and its hardware remain source-controlled; the coupon does not prove every bearing at that remote dock post.

**Deck evidence boundary.** No whole deck needs to be built for this assignment. The frozen deck has 74 box unions and 102 simple subtractive box/hex/cylinder features, no nested union/cut in these operands. A future reviewed local native reconstruction can restrict its complete Boolean expression to each witness column (expand to cover the virtual probe displacement). Conservatively enumerate all potentially intersecting primitives in their actual world placements, include the original base if it intersects, retain rejected IDs/bounds and prove commutation of clipping with the unions/differences. The dock-P0 locality is positively supported by U40, with lower link U41 where relevant and holes C48–50 by height. At the frame mounts inspect U17 and U26/U27, C16–19. Validate the actual contributor set per column; these named features are not a blanket allowlist. Label a restricted deck witness as local reconstructed geometry. If the collector cannot establish that equivalence or is restricted to the two native operands, require analytic-only labels for deck support and leave native deck-seat coverage open. The cap and dock head seat checks similarly require the actual upper-collar, cap hardware and dock-strip bodies. A protected point in the tray cannot impersonate an unseen mate.

## Handoff limits

The proposed order is input/receipt identity, independent construction of both arms, complete native section and root comparison, bounded seat/support probes, then the preregistered nominal clearance and Ø5 positive controls with unchanged operand states. The native pair separation certificate, partial-receipt/resource limits and final preregistration remain with the coordinator. If the complete native coverage cannot fit the admitted workload, agree a narrower independently named result or split the fixture **before** registration. No operational 98-mover extraction, print/tolerance result or production acceptance is implied.

Both private plan files were re-read after the distance-method update. Final reviewed plan SHA-256 values are 57812088b6c86212e493b215900e12301c8331c37cf607573b2949b93b48c7e5 (Markdown) and 41a368f4d32455e13cf8f247dc91586242da6f6c509a1b6b4d40b0cb8e038358 (JSON). The pinned OCCT method leaves actual OCP binding and hosted controls open. It changes none of the two arm definitions or protected features above.
