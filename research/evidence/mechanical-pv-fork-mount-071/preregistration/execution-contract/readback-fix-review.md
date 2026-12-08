# PV 071 same-descriptor readback review

**Spec PASS. Quality PASS for bounded source publication and ordinary guarded CI.**

Hosted run 47977118537 observed 159 passes, eight skips and one failed assertion. The fsync observer could not pread the write-only descriptor. The source already called fsync. Read/write modes now preserve exclusive creation (x+b) and append writes (a+b). After flushing and observing the existing physical cap, the writer checks exact bytes on the same descriptor with one bounded sentinel byte, then fsyncs. For appends this verifies the complete expected ledger prefix. A mismatch fails before index/current promotion. This is an evidence integrity check, and the observer test is unchanged.

Reversing the mode replacements and six new readback lines reproduces the exact previous digest. The original helper prefix and all four frozen test digests match. Python 3.11 AST parsing passed. This review performed no tests or native execution. Hosted revalidation and zero-skip native qualification remain open.

- Fixed source `12feb265d3808c312ec644f5f6696f458026509d42d94215642fb38630a1d29d`
- Original failure archive `2468fecad02eddeca2b3fd5ed7ee80dbba0b56993778d642288a869079eb88c5`
