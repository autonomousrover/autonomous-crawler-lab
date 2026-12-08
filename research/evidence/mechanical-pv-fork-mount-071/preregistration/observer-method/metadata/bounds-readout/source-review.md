# PV071 native bounds diagnosis and regression source review

**Spec PASS. Quality PASS for guarded ordinary test-only RED preparation.**

The observed V3 bounds error arises when the reader calls `Get()` after populating the box and observing a nonvoid result. The 38,315-byte cached Bnd.pyi is byte-identical to the member of the committed 147,105-byte bindings archive. It declares CornerMin and CornerMax as point-returning, gap-inclusive methods with void-box protection. The proposed readout preserves the same box, Add_s flag, void gate and six-component binary64 ordering. These static facts do not establish successful V4 bounds behavior.

Reversing the single 5,574-byte insertion restores the original test. Only the existing roster-lineage method grows. Its original body, nine other method bodies and all ten IDs are intact, including the 38 import controls. The synthetic positive reaches the unpatched private properties path and retains the observed Get conversion error before an explicit assertion fails. Void, throwing corner/coordinate, and nonfinite-tag cases preserve the intended guard distinctions. The profile changes only its fixture recipe, and each controller/reader hash-literal reversal restores the prior file. The reader still calls Get.

No test was run in this review. The next step is a guarded ordinary semantic RED observation. Native bounds, QSEP ownership, later operations, and all engineering qualification remain unverified.
