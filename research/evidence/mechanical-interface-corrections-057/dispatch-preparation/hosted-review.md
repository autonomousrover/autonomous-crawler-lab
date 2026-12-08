# Hosted dispatch review

Source 9455ae4fc7cf4f9d3a30a3787c5209e8854e97e2. Package SHA-256
9489e909d35a28f91b631d114df1d172abfb0e60d05561f4c8dc928fac83241d.
Local read-only review, reservation N/A, hosted run N/A. Reverse patch check
confirmed the worktree matches the package. Both vendored hashes matched the
installed Research Workflow 0.8.0 files. Reviewed the preparation report, mode
README, job-dispatch contract and cloud execution reference. No network,
dependency installation, CAD, capture, or new test execution was needed.

**Spec and method verdict — changes required.**

1. One-shot semantics are incomplete. Each manual dispatch is a separate
   run with attempt 1. An identical manual marker can execute twice in serial,
   since the reservation ID includes the new GitHub run ID and shared host
   state only covers the current runner. A deleted-and-recreated push branch
   also satisfies the creation predicate. See workflow lines 24–31 and
   hosted_dispatch.py lines 62–80 and 359–361. Either enforce the one-shot
   request across GitHub runs or make the accepted run a single create-only
   push and enforce the required ref history through repository controls.
2. The request binds itself to its actual parent without independently
   identifying a reviewed source. Any different parent with a matching
   request field and unchanged workflow can pass. See hosted_dispatch.py
   lines 83–91 and 335–339. The controller must verify the marker parent and
   commit against the frozen review before issuing the only authorized push.
   If the workflow is meant to enforce approval itself, it needs an
   independent reviewed-parent anchor. This is separate from first-attempt
   validation.
3. actions/setup-python runs before host admission and can download/install
   its pinned runtime on a tool-cache miss. See the workflow at lines 46–52.
   Use the already-present system Python as launcher, then require the pinned
   executable to be cached or install it as a supervised phase. Sparse
   dispatcher checkout is a separately small bootstrap; bounded research
   input fetch, native dependencies, topology work and capture are already
   inside fresh check/run pairs with the same policy and shared state.

**Quality verdict — changes required.**

4. Probe temporary STEP work bypasses the scratch ceiling and cleanup misses
   its coupon variant. The probe writes 057-step-* and 057-coupon-* under
   out.parent (probe lines 206 and 653), while v0.8.0 monitors only its owned
   TMPDIR (launcher lines 365–367, 398–399). The coordinator only removes
   057-step-* and indexes the containing stage directory, while the raw upload
   only includes the interface result subdirectory (hosted_dispatch.py lines
   305–315, 355–368; workflow lines 60–69). A dispatcher kill during coupon
   export/reimport can leave a private temporary in the index without a
   matching artifact. Send both temporary classes into the launcher-owned
   scratch and index exactly the raw upload tree.

The process-group shim targets the exact pinned executable and reinterprets
negative force-close signals for its current child IDs. I found no confirmed
unrelated-process mis-kill path in the reviewed Playwright integration. The
headless sandbox setting, fresh profile, loopback interception, source-blob
validation, distinct Chromium provenance and absence of a new 056 actual
execution are preserved at the static integration points. The capture input
set covers the viewer's current fetch paths. Neither Linux sparse object
fetch behavior, native wheel installation, descendant group membership nor
Chromium sandbox startup was measured on the executing host.

Next checkpoint: controller resolves the findings and requests review of the
amended source before any hosted execution. Review labor left no scratch,
subprocess, reservation or hosted run.

## R2 re-review

Source 9455ae4fc7cf4f9d3a30a3787c5209e8854e97e2. Exact R2 review package
SHA-256 2ecc8ef0cf63f8c63b5bf209d9fc98a00b92248816bb2bdbb225a2804a331380.
The reverse patch check confirmed the package matches the worktree. Workflow,
coordinator, probe, and probe-test hashes matched the controller's handoff.

**Spec and method verdict — pass.** The workflow and Python gate both accept
only a first-attempt push that creates the exact mode ref. There is no manual
entry point. The history reader uses a bounded anonymous GET against the
exact workflow and branch and validates the complete observed push-run set
before accepting the current run ID and head. Missing current run, malformed
or incomplete history, older observed run and HTTP failure deny admission.
The receipt records page digests. The controller is responsible for verifying
the approved source parent and exact request-only diff, checking absence of
the remote branch and earlier runs before the single authorized creation, and
preserving the resulting refs and history. The in-run guard enforces source
binding. This pass depends on the stated preservation contract.

**Quality verdict — pass.** The workflow uses installed system Python to
bootstrap and native mode fails closed before hydration on a missing or
mismatched cached 3.11.15 executable. Each expensive phase still uses the
same mode policy and default shared host state for check and locked run.
Both temporary STEP paths use the launcher-owned TMPDIR while the retained
files stay in the indexed upload subtree. The compact diagnostics copy has
per-file and aggregate limits and explicit omissions. The process-group
shim and its browser isolation controls are unchanged since the first review.

The controller supplied the successful 33-test checkpoint. This re-review
used static checks only. Runner-side availability and API visibility,
sparse input hydration, native installation, CAD and sandboxed capture
remain to be observed on the actual hosted run. Next checkpoint is the
controller's preflight before any authorized single branch creation.
Review backend local, reservation and hosted run N/A. No scratch,
subprocesses, or reservations remain from this review.
