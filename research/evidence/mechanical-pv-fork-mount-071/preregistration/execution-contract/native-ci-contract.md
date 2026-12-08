# PV071 guarded native CI contract

**Test-only proposal. No runner, workflow override, native CI job or qualification exists.**

Eight pure tests target the absent `tools/pv071_native_ci.py`. They cover denied admission, source/marker and input drift, runtime gating, exact ten zero-skip results, guarded command order, full failure evidence and a reaped child timeout. Initial hosted RED must be eight explicit missing-runner assertions before import. No tests ran here.

## Immutable push profile

Producer A contains the reviewed runner, helper, tests, closure and fixed dependencies. Create branch `ci/pv071-native-<full A>` at commit B. B changes only `.github/workflows/mechanical-r2.yml`, with subject `Qualify PV071 native software <A>`. Validate the first created, nonforced push, attempt 1, exact repository/ref/parent/message/one-file delta and actual source hashes before installation. Record A/tree and B/tree separately. The workflow has no embedded own commit hash, so there is no self-reference. Canonical workflows remain unchanged. No default-branch workflow_dispatch or old controller is used.

The JSON companion freezes the small public API, nine fixed input hashes, exact ten native test IDs and proposed workflow text. The workflow is a single Ubuntu 24.04 job with a 30-minute watchdog, sparse checkout of small inputs and always-uploaded CI reports/logs. It contains no setup-python or unguarded installation step. The template remains text in this contract; no workflow file was edited.

## Execution and resources

Use two serial phases: install, then tests. Each gets a fresh packaged v0.8 shared-state `check` and locked `run`, using byte-identical native070 policy: 720 seconds, 4 GiB RSS, 1536 MiB owned scratch, 6 GiB free-disk reserve, 2 GiB available RAM, one job/thread and 4 MiB stdout. Denial starts no install/test child. No state override or limit relaxation is permitted.

Reuse the reviewed standalone installer and exact 58-package binary lock. Installation, venv creation, pip checks and actual library/prefix identity checks all occur inside the guarded install phase. Tests use that verified venv with `PV071_REQUIRE_NATIVE=1`, the pinned closure, a 240-second child supervisor and zero skips. Wrong runtime or source stops dependent work.

Keep existing locations: dispatcher-owned TMPDIR for temporary archive/work, retained `OUT/toolchain` for Python and venv between phases, and `OUT/{summary,reports,logs}` for CI evidence. Preserve cache/shared-state locations. Report retained toolchain bytes separately: launcher scratch accounting covers its owned TMPDIR, not the retained toolchain. No new aggregate policy or stronger guarantee is claimed. Filesystem-free admission remains active in both phases.

## Results and recovery

The compact root manifest is at most 8 KiB and references complete source/runtime/test/log reports by path, byte count and SHA256. A pass requires exactly the ten expected methods, each started and successful once, with no failures, errors, skips, expected failures or unexpected successes. Source A/B and actual toolchain remain explicit.

Preserve complete failed output and partial timeout reports. A 240-second supervisor must record actual termination/reaping of its own child. A transport or observation timeout does not establish job failure; save the handle and inspect that same run rather than retrying. Upload reports/logs rather than the retained toolchain. These are CI results, not C00–C09 fit evidence or collector-retention credit.

Only source reads/writes, AST parsing and hashes occurred here. The local shared guard remains denied. No runner/native import, tests, installation, network, job, delegation or cleanup occurred. Root owns independent review, observed hosted RED, later implementation and any actual native execution.
