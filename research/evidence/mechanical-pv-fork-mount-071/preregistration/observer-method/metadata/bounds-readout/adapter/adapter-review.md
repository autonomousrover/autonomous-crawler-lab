# PV071 bounds adapter source review

**Spec PASS. Quality PASS for guarded ordinary verification.**

The reader replaces one expression in `_Recorder.properties`. It now records the existing box’s `CornerMin()` and `CornerMax()` through `_xyz`, preserving minimum XYZ followed by maximum XYZ and the existing binary64 encoding. The same populated box, Add_s false argument, void check and exception handling remain intact. The exact inverse restores every other source byte.

All 13 protected pins and the qualified helper prefix verified. The frozen test and observed hosted RED remain bound to the original Get adapter. No test, native operation or job ran during this source review. The amended source needs full ordinary GREEN and a separate native launch review.
