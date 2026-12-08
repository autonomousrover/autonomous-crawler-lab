# Actual 070 closure diagnosis

**Run 47936545214, job 147038601642 failed its scientific closure check and independently overflowed the terminal manifest.**

The only unequal join is E6 upper P/face/0.0.1, outer wire P/0/0/1/0. At shared vertex V7, edge 7 ends at u=112589990684269/2^50 mm and edge 8 starts at u=112589990684256/2^50 mm. Both v coordinates equal 577023702256845/2^47 mm. The signed difference, next start minus previous end, is (−13/2^50,0) mm, about −1.1546319456101628e−14 mm along world Z. E7 advances in +u and overruns the start of E8. This is not evidence of an open physical volume.

Face chart origin is (22,193.25,141) mm, u points along +Z and v along +X. Both coedges are REVERSED. E7 traverses V6→V7 on a native 2D line with direction (−1,0), with decreasing directed parameters. Its u displacement equals the retained parameter span. E8 traverses V7→V1 on a line with direction (0,+1) and constant u equal to represented top-Z minus 141. Their native UV Values already differ: u7=0x1.9999999999b40p−4 and u8=0x1.9999999999800p−4. At world z≈141 the discrepancy is 13/32 of one binary64 ULP; both native surface Values and the shared vertex have identical XYZ bits. E7 and E8 have actual successful native IsSame and IsEqual checks for returned 3D edge, pcurve edge and pcurve face. Source order, signed traversal, shared vertex identity and exact affine arithmetic reproduce all 18 emitted coedge proofs. Seventeen of the 18 cyclic joins match exactly, including the wraparound. The measured source-representation mismatch suffices to explain the failure. Its historical cause and pcurve storage ancestry are unknown.

Both individual coedges passed their bounded 3D corroboration. For measured E7 the v2 exact-slope diagnostic is true, exact-intercept false, signed intercept residual Z −2⁻⁴⁶ mm, maximum squared discrepancy 2⁻⁹² mm². The earlier synthetic test had different unmeasured coefficients. Bounded 3D evidence does not change the required exact UV closure. P before/after states agree, the native root analyzer reports valid, the shell reports closed, and the wire has its native Closed flag set. A standalone native wire validity analysis was not separately executed in 070. The exact UV predicate has its own observed result.

All five method controls qualified. E5 emitted 20 segment/strip rows, no crossings and four completed seeds: lower face IN/OUT and upper face OUT/IN on lower/upper strips. NoWires and Rejected were false throughout those four. E6 lower reached its full-closure check and E6 upper emitted individual affine results, then failed closure before its strip and seed tests. No P-outcome, no qualified_edges and no local trim qualification. The attempted manifest’s empty owner-level unreached list only means P started.

Scientific status from attempted-manifest.json.gz is failed, “ValueError: Exact UV wire closure failed.” Its 142,170-byte expanded terminal was 11,098 bytes over the 131,072-byte reserve. The separate 447-byte manifest reports “Manifest overflow” and pins the 47,775-byte gzip plus expanded hash. Neither failure cancels the other.

No repeat of this strict ring run is needed. The discrepant join is at the excluded E6 longitudinal endpoint (represented x=26.1) and t≈0.1 mm, above the 0.05 mm strip. That location does not waive the registered full-ring gate. Prioritize separately established macroscopic 056 collisions (PV fork screw/deck–PCB10 tray) under a new protected-design correction if advancing hardware integration. The tiny UV difference provides no physical cut dimension. If the blocked local certificate itself remains decision-critical, a distinct prospective question could rigorously enclose every geometrically admissible join connection and prove all of them stay off the *unchanged* strips with the same whole-cell winding. It would require a justified uncertainty model, full enclosure and independent adverse controls. This is a proposal only; it neither snaps the vertex nor relaxes 070 or qualifies PCB8.

## Direct evidence

- wire — `P-043-face.json.gz#/face/wire_inventory/0`
- E7_native — `P-038-coedge.json.gz#/coedge/curve2d/values/0`
- E8_native — `P-040-coedge.json.gz#/coedge/curve2d/values/1`
- E7_end — `E6.upper-affine.json.gz#/coedges/P~10~10~11~10~11/end_uv`
- E8_start — `E6.upper-affine.json.gz#/coedges/P~10~10~11~10~12/start_uv`
- P — `P-observed.json.gz#/faces_by_path/P~1face~10.0.1`
- terminal — `attempted-manifest.json.gz#/error; /qualified_controls; /qualified_edges; manifest.json#/attempted_manifest`
- E5 — `E5-strip-intersections.json.gz#/checks and /crossings; four E5-*-seed.json.gz#/observation/state`

The companion JSON contains exact source and raw SHA-256 digests, gzip expanded hashes, all 18 signed joins, native scalar records and the four completed E5 seed receipts. Read-only comparisons used standard-library JSON, binary64 decoding and rational arithmetic. No native code, solver, tests, rendering, new protocol or geometry changes.
