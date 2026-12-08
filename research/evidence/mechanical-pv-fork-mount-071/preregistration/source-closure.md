# Prospective PV071 source closure

Read-only source investigation. No CAD/native imports, tests, jobs, network, implementation or adoption occurred. Local admission remains denied. Only the two owned .tools reports are saved.

## Source identity and immutable inputs

Local source b778c5015af9c877332bdda6cfae8bc5d7dfaf89, tree 0aeec85e889ba61317e49bc93ba92151d6cd8bca, design-equivalent canonical 9b43244e47c9a54e21bfa90ebb64a8c6ceba9e56. Historical 056 producer ec3613b07d71b56f0af1f5e352ff44840919b4ca; packet 3c6a9e56c2b2158010849db401d04a96ad3782e5. Adjacent JSON records exact bytes, SHA256, Git blobs, historical ref membership, source lines, AST dependencies and canonical subrecord fingerprints.

The 15,029,673-byte configs/mechanical-r2/system-placement-056-freeze.json (SHA256 639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0) parses exactly equal to the 8,048,838-byte executed results/mechanical-r2/056-run-01/design.json (SHA256 9fa98b2ddb1a23d902db9586552d776d8ca4072fb6f6261acdc574f2203a4d31). The bytes differ. A packet-bound executed descriptor can avoid hydrating the larger freeze, with both provenance identities and deterministic equality evidence retained.

The full prepared record has 3402 instances, 1448 contacts, 148 mounts, 520 required references and 3402 required-native IDs. Native-properties.json is 1,787,544 bytes, SHA256 d0bcf0543f92a4d415f8960fc6a01fef0f9e0a1a791f815ae230b0f693ccb402. Recorded fork bounds are [134.99999985,118.99999985,209.99999985]..[159.00000015,148.0000001,244.50000015], valid true. These are archived nominal observations, not candidate results.

## Minimal source seams

Pure recipe convention: study.relative:145, union:148 and cut:151 append parent-relative children from world primitives; fasten:156 creates the screw/nut proxies, two lower cuts, mount and three bounded contacts. exterior.mounted:70 adds the 9×9×6 support boss and upper bore; exterior.prepare:145–151 constructs the fork. A new versioned stdlib-only helper can patch the already prepared record without importing or rerunning study/exterior/docking.

The smallest native project closure is experiments/mechanical_r2_cad.py (82,251 bytes, SHA256 4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d) plus experiments/mechanical_r2_boolean.py (1,682 bytes, SHA256 ac6921e3e540862207f0e4df64b48b113e4db5aa8a57a12db8807be0fff0e62b). Their current Git blobs match producer056. Both top-level imports are standard library only. Verify absolute path containment, exact source bytes/SHA and revision, then load under explicit private names. Avoid an experiments namespace import or fallback search path.

cad.native:254–277 recursively makes box/cylinder/hex, fuses unions, cuts holes and cuts, then applies parent xyz. It calls only lazy build123d, recursive native and round_at:142→primitive:136. A hex size[0] is circumscribed diameter. Child xyz is relative to its owning parent. Preserve binary64 source values rather than rounded hand-entered coordinates. It builds private fresh primitives and enforces one solid; explicit validity, finite positive volume and native bounds remain necessary.

boolean.raw:11–26 configures serial non-destructive OCCT before Build and rejects failure/null. operate:31–37 rejects invalid and nonfinite/negative volume. common/cut/fuse/volume:39–43 are the robust reuse seam, dependent only on math and lazy build123d/OCP. cad.intersection:280 converts None to zero and is unsuitable for qualification.

system_cad.limited:67, solid_pairs:72–121 and pairs:123–129 are the existing owner-pair contact-excess pattern: bounded volumes, common, subtract all authorized masks, preserve errors, reject invalid/empty. system_cad.seats:160–171 checks three directional positive joint bearings with individual annular probes. exterior.bearing_paths:192 plus audit:580–582 contains fork↔PVplug ±0.02-mm probes. They are source patterns, not capacity evidence. Importing system_cad pulls cad/boolean/study→population, loads, ligaments, checkpoints and features, so use a new narrow observer rather than its broad module import. Exact dependency calls/imports are in JSON.

Existing travel:185, translation_path:238 and release_screw:272 are sampled paths. They do not provide continuous 071 coverage. New versioned directed continuous observers, host-attached masks and bounded durable journals are necessary; this source report does not design their protocol. Do not invoke native_shapes, frame_design, exterior.prepare, P126 import, an old failed controller, or any frozen-geometry mutation.

## Scoped record pointers and conservation

Executed descriptor pointers: /instances/exterior~1pv-plug-fork, /instances/frame~1lid, four /instances/exterior~1fork-{0,1}-{screw,nut}; /mounts/126 and /127; /contacts/1376…1381. JSON includes original fork/hardware recipes, native properties and exact canonical fingerprints of these records. Thread regions are 6.4×6.4×2.4; nut shoulder/head seat are 6.4×6.4×0.002. Preserve pair/reason/dimensions and host attachment, replace locations, and retain saved originals for canonical restoration rather than floating inverse arithmetic.

Service arrays are /exterior/service, /exterior/lid_release, /exterior/gnss_removal, /exterior/bearings/28 and /29, and required-native rosters. Actual recorded roof membership is /checks/33/moving in cases/service-extraction.json and contains the fork and both screw/nut pairs. That roof lift check passed, while the whole service case failed. Check27 is J1103 release;28 access-slide service;29…32 frame lid screws. No archived individual PV-fork screw release is established by those checks.

Static conservation test references: system17 preserves 31 cassettes; system62 detects deleting battery row and instance against independent baseline; system75 detects missing exterior/harness; system153 detects deleting candidate expectations; cad34/121 detect missing/unknown references. Inventory21 keeps all original references during one-pack replacement;28…44 reject deletion/MPN/quantity/included-parent drift;391 checks complete source populations;427 rejects wrong baseline hash. Exterior17 preserves one source panel/camera;29 cable/datum values;46 real attachment endpoints. These tests were read, never run. New patch tests must independently conserve full references, quantities, service membership and untouched subrecords.

## Complete ROI feature closure

ROI [126,138,201]..[160,158,211] is closed. All 19 lid unions and 40 cuts were read; there are no holes. Only unions8/9 and cuts15/16/17/18 meet it. The base sheet contributes [126,138,208]..[160,158,210]. The complete table follows. Machine JSON carries exact rational bounds, canonical record hash and strict disjoint-axis witnesses for every omitted feature.

| Feature | Kind | World lower | World upper | ROI |
|---|---|---|---|---|
| union[0] | box | (33, -10, 208) | (43, 0, 211) | excluded |
| union[1] | box | (33, 210, 208) | (43, 220, 211) | excluded |
| union[2] | box | (267, -10, 208) | (277, 0, 211) | excluded |
| union[3] | box | (267, 210, 208) | (277, 220, 211) | excluded |
| union[4] | box | (20.5, 2.5, 202) | (29.5, 11.5, 208) | excluded |
| union[5] | box | (20.5, 108.5, 202) | (29.5, 117.5, 208) | excluded |
| union[6] | box | (174.5, 2.5, 202) | (183.5, 11.5, 208) | excluded |
| union[7] | box | (174.5, 108.5, 202) | (183.5, 117.5, 208) | excluded |
| union[8] | box | (135, 139, 202) | (144, 148, 208) | retain |
| union[9] | box | (150, 139, 202) | (159, 148, 208) | retain |
| union[10] | box | (173.5, 46.4189975615, 202) | (182.5, 55.4189975615, 208) | excluded |
| union[11] | box | (171.5, 137.5, 202) | (180.5, 146.5, 208) | excluded |
| union[12] | box | (171.5, 191.5, 202) | (180.5, 200.5, 208) | excluded |
| union[13] | box | (56.5, 148.5, 202) | (65.5, 157.5, 208) | excluded |
| union[14] | box | (109.5, 148.5, 202) | (118.5, 157.5, 208) | excluded |
| union[15] | box | (187.5, 146, 202) | (196.5, 155, 208) | excluded |
| union[16] | box | (231.5, 146, 202) | (240.5, 155, 208) | excluded |
| union[17] | box | (208, 139.5, 198) | (230, 142, 208) | excluded |
| union[18] | box | (208, 142, 198) | (230, 151, 201) | excluded |
| cuts[0] | box | (243, 86.5, 207.9) | (305, 133.5, 210.1) | excluded |
| cuts[1] | box | (207, 111.5, 207.9) | (241, 138.5, 210.1) | excluded |
| cuts[2] | cylinder | (36.25, -6.75, 207.9) | (39.75, -3.25, 211.1) | excluded |
| cuts[3] | cylinder | (36.25, 213.25, 207.9) | (39.75, 216.75, 211.1) | excluded |
| cuts[4] | cylinder | (270.25, -6.75, 207.9) | (273.75, -3.25, 211.1) | excluded |
| cuts[5] | cylinder | (270.25, 213.25, 207.9) | (273.75, 216.75, 211.1) | excluded |
| cuts[6] | hex | (21.7091034656, 3.70910346562, 201.9) | (28.2908965344, 10.2908965344, 207) | excluded |
| cuts[7] | cylinder | (23.25, 5.25, 206.9) | (26.75, 8.75, 210.1) | excluded |
| cuts[8] | hex | (21.7091034656, 109.709103466, 201.9) | (28.2908965344, 116.290896534, 207) | excluded |
| cuts[9] | cylinder | (23.25, 111.25, 206.9) | (26.75, 114.75, 210.1) | excluded |
| cuts[10] | hex | (175.709103466, 3.70910346562, 201.9) | (182.290896534, 10.2908965344, 207) | excluded |
| cuts[11] | cylinder | (177.25, 5.25, 206.9) | (180.75, 8.75, 210.1) | excluded |
| cuts[12] | hex | (175.709103466, 109.709103466, 201.9) | (182.290896534, 116.290896534, 207) | excluded |
| cuts[13] | cylinder | (177.25, 111.25, 206.9) | (180.75, 114.75, 210.1) | excluded |
| cuts[14] | cylinder | (135, 111, 207.9) | (161, 137, 210.1) | excluded |
| cuts[15] | hex | (136.209103466, 140.209103466, 201.9) | (142.790896534, 146.790896534, 207) | retain |
| cuts[16] | cylinder | (137.75, 141.75, 206.9) | (141.25, 145.25, 210.1) | retain |
| cuts[17] | hex | (151.209103466, 140.209103466, 201.9) | (157.790896534, 146.790896534, 207) | retain |
| cuts[18] | cylinder | (152.75, 141.75, 206.9) | (156.25, 145.25, 210.1) | retain |
| cuts[19] | hex | (174.709103466, 47.6281010271, 201.9) | (181.290896534, 54.2098940958, 207) | excluded |
| cuts[20] | cylinder | (176.25, 49.1689975615, 206.9) | (179.75, 52.6689975615, 210.1) | excluded |
| cuts[21] | hex | (172.709103466, 138.709103466, 201.9) | (179.290896534, 145.290896534, 207) | excluded |
| cuts[22] | cylinder | (174.25, 140.25, 206.9) | (177.75, 143.75, 210.1) | excluded |
| cuts[23] | hex | (172.709103466, 192.709103466, 201.9) | (179.290896534, 199.290896534, 207) | excluded |
| cuts[24] | cylinder | (174.25, 194.25, 206.9) | (177.75, 197.75, 210.1) | excluded |
| cuts[25] | box | (230, 160, 207.9) | (239, 178, 210.1) | excluded |
| cuts[26] | hex | (57.7091034656, 149.709103466, 201.9) | (64.2908965344, 156.290896534, 207) | excluded |
| cuts[27] | cylinder | (59.25, 151.25, 206.9) | (62.75, 154.75, 210.1) | excluded |
| cuts[28] | hex | (110.709103466, 149.709103466, 201.9) | (117.290896534, 156.290896534, 207) | excluded |
| cuts[29] | cylinder | (112.25, 151.25, 206.9) | (115.75, 154.75, 210.1) | excluded |
| cuts[30] | box | (199, 142, 207.9) | (231, 159, 210.1) | excluded |
| cuts[31] | hex | (188.709103466, 147.209103466, 201.9) | (195.290896534, 153.790896534, 207) | excluded |
| cuts[32] | cylinder | (190.25, 148.75, 206.9) | (193.75, 152.25, 210.1) | excluded |
| cuts[33] | hex | (232.709103466, 147.209103466, 201.9) | (239.290896534, 153.790896534, 207) | excluded |
| cuts[34] | cylinder | (234.25, 148.75, 206.9) | (237.75, 152.25, 210.1) | excluded |
| cuts[35] | cylinder | (209.75, 144.75, 197.9) | (213.25, 148.25, 201.1) | excluded |
| cuts[36] | cylinder | (223.75, 144.75, 197.9) | (227.25, 148.25, 201.1) | excluded |
| cuts[37] | box | (211.5, 144.75, 197.9) | (225.5, 148.25, 201.1) | excluded |
| cuts[38] | cylinder | (281.25, 148.051862255, 207.9) | (284.75, 151.551862255, 210.1) | excluded |
| cuts[39] | box | (248, 176, 207.9) | (272, 200, 210.1) | excluded |

Do not turn the table into a blind allowlist. Verify full source SHA, all 59 feature records and their hashes; recompute all conservative bounds; include tangencies; require an exact disjoint-axis witness for every omitted feature. Reject unknown geometry/transform/schema or changed source/case bounds. The algorithm uses Fraction.from_float through ancestor translations; hex/cylinder use conservative circumscribed-square bounds, positive unions expand bounds, cuts never shrink broad phase. All present lid features are flat/unrotated. For adverse printed cases expand all affected features before pruning. Nearby cuts14 ends at y137, nominal 1 mm below ROI; that alone is not a universal tolerance proof. Clip faces are computational, not manufactured outside faces or structural supports.

The JSON also includes all fork feature indices/bounds and original whole fork/hardware records. Preserve the three upper unions and four throat cuts in world coordinates when rebasing; do not regenerate from rounded dimensions. Native AABBs have recorded OCCT tolerance expansion and are distinct from exact nominal conservative recipe boxes.

## Supplier data and short M3 check

Integration observations /hardware/0 and /hardware/1 retain SSCF-M3-10-A2 and HPN-M3-A2, vendor/datasheet URLs, supplier ranges and missing data. Head diameter5.32–5.50, head height2.86–3.00; nut AF5.32–5.50, height2.15–2.40. Screw length tolerance is unknown. These are proxy solids without helical threads or actual underside bearing detail. Nut minimum2.15 cannot satisfy inherited engagement≥2.4 over the whole supplier interval; retain this failure.

Prusament PETG is followup-observations /records/4; TDS SHA256 040164092e1986ed6a7daea37367ddcdfedc55105f9b7a01a23a4dc7682f34e9. Its family print properties are not a qualified fork strength/creep allowable. P126 maker PDF/drawing and 709,155-byte STEP are retained in solar source paths; STEP SHA256 a6aee577dab9c66c5f679ad6f324bc2c45dc0b6d53e6f80dd59b7176f5d505b9. Tensility54-00060 belongs to10-02875; retained drawing paths, SHA/bytes and root-source-manifest URL provenance are in JSON. Undimensioned pin projection remains conditional. No new supplier research occurred.

The existing female/female M3 hex candidate is Wurth970250354 at selection /hardware/tray_standoff_m3: length25 mm, AF5 mm, nominal thread depth10 mm each, drawing001.003(2020-07-28). This does not fit as a 5-mm body and is not installed final BOM. Its manufacturer drawing archive returned403 and has no retained drawing hash; distributor confirmation SKU732-12881-ND confirms the ordering URL, not effective full-thread/chamfer limits. Actual inventory MECH7 is superseded integral PETG bosses/captive nuts, quantity0; other spacer rows are printed GNSS parts. No already sourced short female-through M3 member with exact manufacturer drawing and minimum usable thread was found. Do not adopt the25-mm candidate or infer engagement from nominal body length.

## Size and execution risks

Keep committed056 descriptors as inputs; do not duplicate8/15 MB as new publication/archive payloads. Native properties1.79 MB suffice for archived broad-phase reference.056 mesh.json.gz32,969,405 bytes is unnecessary. P126 STEP is unnecessary for the isolated six-owner coupon. Small extracted fixtures need complete upstream source identity, feature-exclusion and whole-roster conservation fingerprints; extraction is not a native result.

Existing070 hydration pins exact21 current paths and17 archive paths, not a generic071 route. A separate versioned closure is needed; preserve historical pinsets and resource limits. Historical070 archive-member/compressed-report cap4 MiB, stored_limit8 MiB, terminal reserve128 KiB warn against oversized receipts, not justify raising ceilings. Expected hosted runtime Python3.11.15/build123d0.13.0/OCP8.0.1.1.0 is sourced from current hosted configuration, not installed/rechecked here.

New outputs must use an exclusive new stage path. Parent integration owner serializes registration/publication/MCP handoff and any hosted admission. Frozen source geometry, shared registry, failed evidence, published archives and demonstrations stay unchanged.
