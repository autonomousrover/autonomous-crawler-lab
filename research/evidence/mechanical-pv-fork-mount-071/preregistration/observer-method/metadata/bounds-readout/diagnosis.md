# PV071 metadata V3 — bounds adapter diagnosis

**Cause:** the reader calls `Bnd_Box.Get()`, whose return cannot be converted to Python in the actual pinned runtime. That incomplete bounds readout correctly blocks QSEP before owner creation. This is diagnosis only: no source edit, test, subject/native import, network, install, build or job ran.

Actual run48078830817/job147520997279 used A `a2b1aa1df5c9c71767eec83cf805181a16bad981` (tree `1eac5de356df1e8b59fb2fade50b6b485818f893`) and failed B `56da16cdbd1668a688d81b83ab55cd2c266f1395` (tree `36d44f574cd43c6b03094e4ac33012bbbd1df85d`). B remains observe-only. Root's verified failure receipt is `9f287bdb909064ff2c5e3c3deb6e5a9a1c1d838dff453af92ad3cf02e8a59876`; root owns complete provider/artifact verification.

## Actual retained distinctions

Bounded stdlib gzip reads checked all48 indexed objects' compressed/raw sizes and SHA256s and inspected all34 metadata records. There are **32 partial shapes and2 unavailable outputs**, not34 missing shapes. The result's `unavailable_capture_ids` intentionally includes every non-available record.

The32 partial records are14 sources,14 parser readbacks and QSEP's4 before/after inputs. Each retains BREP, topology and geometry, native_validity=true, no unsupported geometry and no nonfinite tags. Each has exactly the same sole properties error: native-bounds TypeError, `Unable to convert function return value to a Python type! … (self: OCP.OCP.Bnd.Bnd_Box) -> Bnd_Box::Limits`. Bounds are nonvoid but coordinates null; the observation error truthfully marks incomplete native properties.

Each retained partial topology reports86 ordered occurrences,1 SOLID occurrence,1 unique SOLID and34 unique entities; geometry retains8 vertices,12 edges,6 faces and34 adjacency rows. Those are observed source-box payload counts, not86 solids or a general Boolean-output bound. Physical deduplication leaves12 BREP objects,34 metadata,1 context and1 stream object; it grants no forecast/storage credit.

QSEP.result and its readback are truly unavailable: no owner was constructed, Perform.called=false, no operation-status was committed, and native error/warning flags are null. Two logical diagnostic records reference one17-byte frame with state0 (unavailable) and zero payload. They are not successful empty dumps, an empty COMMON result, or native alerts.

## Source chain and exact API evidence

Current reader94,676B SHA256 `f17b7a84712bfea6796136758006a074995cfc482be6a4caa21cf48b7da5fa24` and helper240,916B `99812fc7eaa1f5db3f4911699a8aae0e86531eb8d6c65c2c6bc986a008fbb067` match the retained producer map.

Reader `properties` line916 creates the actual Bnd_Box, calls unchanged `BRepBndLib.Add_s(shape,bounds,False)`, observes IsVoid=false, then calls Get at935. Capture940 propagates properties.errors into partial availability. Before_guard1129 rejects source.A/QSEP.argument.before as incomplete before source comparison, fresh state checks or owner/Perform. The generic rejection text lists changed/invalid/nonfinite/incomplete alternatives; it does not prove mutation, invalid geometry or nonfinite values. The retained fresh-state/observed-byte fields are null at this early rejection.

Cached exact-version `.tools/pv071-observer-binding-source/Bnd.pyi` is38,315B SHA256 `a2cb301f194e0f742c82e0f053e1ecea03f744f5e58af594f9bf1b65372bb018`. Get130 is annotated as a six-float tuple, but its documentation mentions a Limits structure. Actual conversion failure overrides that annotation assumption. CornerMax98 and CornerMin103 return gp_Pnt; both explicitly include the gap and reject void boxes. The qualified helper prefix already uses CornerMin/CornerMax at279, supported by its earlier ten-method native evidence; metadata's existing `_xyz`664 also succeeded for retained point geometry. This supports a minimal adapter choice, not a completed new bounds qualification.

## Minimal chosen next design

Keep the **same** populated box, Add_s/False argument, gap/tolerances and IsVoid gate. Replace only the unsupported Get readout with actual `_xyz(bounds.CornerMin()) + _xyz(bounds.CornerMax())`, preserving xmin,ymin,zmin,xmax,ymax,zmax and binary64 hex encoding. Do not invoke positive-only _snapshot, switch to AddOptimal, infer recipe bounds, zero a failure or waive partial/readiness gates. Six scalar min/max getters are also declared floats in the cache, but one explicit reviewed path should be chosen; no exception-driven API fallback is needed.

Root's next test-first stage should exercise the actual private properties function with an explicitly synthetic narrow bbox fixture: all other methods succeed, Get reproduces this Limits TypeError, and the chosen coordinate API provides asymmetric signed native values. Require the six exact ordered outputs and no error; current source should fail meaningfully. Include void/no-coordinate-call, real getter-failure and nonfinite-tag/HOLD controls. These test data are not native proof. After reviewed RED and a bounded adapter change, ordinary GREEN and a fresh separately admitted A/B native run remain necessary. No failed B is retried. Later BOP, actual empty/warning/duplicate behavior and complete66-capture readiness remain unexecuted. All engineering credits stay false.

