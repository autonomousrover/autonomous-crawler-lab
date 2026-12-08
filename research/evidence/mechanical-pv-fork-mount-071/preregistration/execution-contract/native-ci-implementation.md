# PV071 native CI runner candidate

**Source candidate after hosted RED. Independent revised source review passed for guarded hosted software validation. No runner, tests, installation or native job executed here.**

The runner implements the reviewed A/B push profile. Producer A contains the tested runner and inputs; execution B changes only the exact branch-local workflow. It verifies actual event/Git identities, nine fixed hashes and producer file bytes before installation. A/B commits and trees stay separate. The exact workflow template is saved locally; the canonical workflow remains unchanged.

Installation and tests use two serial, fresh shared-state check/run phases with unchanged native070 policy. Heavy children verify their actual reservation, process group and owned TMPDIR before work. The reviewed standalone installer supplies Python 3.11.15 and the exact 58-package binary lock. It deletes the archive after successful extraction; source and hash receipts remain. Retained toolchain bytes are reported separately from the launcher's owned-scratch accounting. Library paths and actual runtime identity are rechecked before native tests.

The test child requires native bindings and exactly the ten frozen methods with zero skips. Its output is both saved intact and streamed through the launcher's output guard. Full source/runtime/results/log/checkpoint evidence is indexed by byte count and SHA256; the root manifest stays below 8 KiB. Failed output and partial reports remain available. Target-fit and research-collector eligibility remain false.

## Source-only timeout correction

The first reviewed source candidate `c1af1d72…` had a real deadline flaw: a child could exit after 240 seconds before the next poll and avoid the timeout flag. Its internal test elapsed time omitted bootstrap and authentication. Root preserved that unexecuted candidate and its HOLD review.

The revised supervisor starts its independent clock before spawning the child. It records the first observed completion and requires that observation at or before the 240-second deadline, including an already-reaped child. Success also requires reaping, complete output EOF and a clean return. Production orchestration independently checks that receipt. A timeout/incomplete record is separate from the original partial report, preserving an interrupted `.tmp` file as well. Direct-child termination and reaping attempts run in `finally`. Unknown liveness or cleanup never qualifies.

## Verification and next step

Only source inspection, AST parsing and hashes were used. The 8 CI tests, 10 native tests, native helper and canonical workflow remain unchanged. There were no imports of this runner or CAD packages, local tests, installs, network calls, submissions, subprocess workers or cleanup. Local admission remains denied and no execution handle exists.

Root can integrate the reviewed source/template and run guarded hosted software validation. Only afterward can actual producer A and a new immutable B be frozen for the native method CI. These CI results will not satisfy C00–C09 raw retention or the original fit, manufacturing, platform and publication gates.

Independent review: `.tools/pv071-native-ci-implementation-review.md` and its JSON report record SPEC/QUALITYPASS for source validation only. Actual runtime, native zero-skip results and timeout mechanics remain unobserved.
