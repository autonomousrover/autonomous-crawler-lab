# PCB8 070 replay capture review

**PASS for the captured replay.** I inspected the original 1440 × 1781 desktop PNG at the submitted SHA-256. The two figure panels, V7, E7/E8 labels, axes, units and unequal-scale note are readable. The full page shows all eight rows, the source hashes and the verified 47,775-byte gzip. It ends with the physical-fit limitation. No visible text overlaps or clips at either edge.

**Caption.** Hosted Chromium replay of native experiment 070. Five method controls qualified. E5 recorded four seed results. At shared vertex V7, the E7 end and E8 start differed by 13/2⁵⁰ mm along the E6 upper face coordinate, so exact closure failed before E6 strip classification. Physical clearance remains unmeasured.

**Alt text.** PCB8 replay with the E6 wall outline on the left and the E7–E8 endpoint offset on the right. Eight rows show five qualified controls, partial E5 results, failed E6 closure and a manifest overflow.

## Source and capture

The displayed replay is `research/evidence/mechanical-pcb8-local-trim-070/visualization/replay.html` at display revision `bdd8926aee70a81a95927499b401881db18606b3` in `pwdel/autonomous-crawler-lab`. Its six assets totaled 139,618 bytes. All six full-file hashes and lengths matched the hosted audit, including the 47,775-byte original gzip with SHA-256 `4aab7a1d26886ce8cb11a9528a702addddf0a178a1510e2c9f751b1511ef4760`. Native run 47936545214 and raw publication `9e58ecc18aa3e9343e44ec21579bdc3746e5b613` are distinct from this later capture. The capture ran under marker `8bf6ba8ee8c418f2e77d685ecf70a24fb967bcf3`, parent `d968442bd93af9e1e5ed03dc2920a9ec21b58d22`, in GitHub Actions run 47943893558, job 147064191533.

Playwright 1.65.2 on Node 26.13.1 used sandboxed headless Chromium 161.0.8206.0 on hosted Linux x64. The reported executable version was “Chromium 161.0.8206.0”. The full-page desktop PNG was captured at 2026-12-07T23:23:51.337Z with a 1440 × 1040 viewport. Its 287,677 bytes hash to `2c2b4b8ed0f07f3a3b59cf28caeaf3823fc5721bfd891a0c68270016122add97`. I verified both provider ZIPs against their acquisition hashes and member CRCs, the three extracted files against the result index (295,178 bytes), and the PNG header against its reported dimensions.

## Native finding and interaction coverage

The archived upper-affine receipt gives E7 end minus E8 start exactly (13/2⁵⁰, 0) mm in the face chart. Both surface evaluations round to the same world vertex. Five controls qualified. E5 recorded 20 strip checks with zero crossings and four seeds. E6 stopped before its strip and seed checks. Zero project edges qualified. The independent storage error preserved a 447-byte final manifest after the 142,170-byte scientific manifest exceeded its 131,072-byte reserve.

The desktop and 390 × 844 mobile contexts each filtered to “E6 exact UV closure”, restored eight rows with Reset and verified the original gzip through one fresh proof-button request. The hosted driver checked horizontal overflow. Only the desktop has a screenshot. The evidence drawer is collapsed in the image, and its interaction was outside the audit. No additional native execution, physical clearance, retention, load or vehicle-fit conclusion follows from this replay.
