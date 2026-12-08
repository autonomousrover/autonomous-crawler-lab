# PV071 native bounds adapter — source freeze

Reader **94,694 bytes**, SHA256 `ea3d4390b8434720c96fdb11b4a2160f2dc65dc47ce0180407da3cc17184e0e2`. Only one expression changed in `_Recorder.properties` line935:

`[_float(x) for x in bounds.Get()]` → `_xyz(bounds.CornerMin()) + _xyz(bounds.CornerMax())`.

It reads minXYZ/maxXYZ from the **same actual Bnd_Box** populated by unchanged Add_s(shape,bounds,False). IsVoid, gap/tolerances, binary64 encoding, six-value ordering/schema, remaining properties, error retention and all before-state/readiness gates are untouched. There is no fallback, positive-only snapshot call, recipe inference or geometry healing.

Root-authorized actual semantic RED48082183941/job147532935034/attempt1 was independently reviewed:195 methods=175PASS+19SKIP+1FAIL+0ERROR; source d9b3ee4761214dbddb0ff5942d2ba6a0c2eaff47, tested merge b4cd6a7f3b1017919ad8aa318aea89804979f897, tree f9e6fd8af516db69b5d9cd801de73d4414272865. Root receipt SHA256 `281a7611675d40662a84196eab43fc9ff0f4be69805ac8c945a7a6770a62c5a1`. Later bounds controls remain unexecuted on this candidate.

Create-only `.tools/pv071-native-bounds-adapter-before/` preserves the old94,676-byte reader `7fa068a04ea502a1ded44a50eabd27698861a0aa0c50201cc6bbccdc45306a4c`, its original1,602-byte properties function and13 protected input pins. Snapshot index SHA256 `c5006255c39d127aa7a33e6e1797c21a84f7536efbeede52eb0e24f4876af6ac`. Reversing this single expression restores every old reader byte/hash and the function. The new function is1,620 bytes, SHA256 `2868768d8470177384f76faddce2d6bec39ee9f09badc771acf0a34fdd947b4c`.

AST, exact one-line/inverse and13 protected-file hash checks passed. Frozen90,150-byte test800608e5…, profile3d48153b…, controller2a892f1d…, helper99812fc7…, native10, observer17/scope, policies, lock, closure and template were not edited. No tests, subject/native imports, network, install/build/jobs, Git/publication/shared-ledger changes or delegation occurred. Runtime corner/bounds behavior and full downstream metadata remain unverified. Root owns source review, full ordinary GREEN and fresh native V4 launch review; B1/B2/B3 remain observe-only. All engineering credits stay false.

