# Mechanical R2 hosted dispatch

The two request modes are `interface057-probe01` and `capture056-attempt03`.
Each uses a single GitHub-hosted Ubuntu 24.04 x86_64 job. The two policies
require 6 GiB free disk and 2 GiB available RAM beyond their declared
reservations. Capacity stays unknown until the runner measures it. Each
phase checks and obtains its own reservation with the same mode policy and
Research Workflow v0.8.0 default shared state. A budget stop or denial ends
the run. The workflow skips GitHub reruns.

A controller verifies the reviewed source SHA against the marker's sole
parent, the exact one-file request diff, the marker HEAD, the absence of the
remote branch, and empty prior hosted run history before publishing the exact
new branch. The marker adds only `configs/dispatch/<mode>-request.json` and
uses the complete message `Dispatch mechanical R2 <mode>`. The request
object has schema_version 1, mode, event `push`, and source_commit (the marker's
one full-length parent SHA). The workflow verifies source binding. The
controller owns approval.

Only the first attempt of a creation push to
`dispatch/mechanical-r2/<mode>` is eligible. Before any expensive phase the
workflow reads public GitHub Actions history for the exact branch and workflow.
It requires the current matching SHA and the oldest recorded run ID, including
earlier canceled or failed runs. Missing, incomplete or unreadable history
stops the job. Keep both dispatch branches and their run history to preserve
this duplicate check. The workflow uses the already installed system Python
3.11 or newer and performs no runtime bootstrap install. The interface job
requires a verified Python 3.11.15 already in the runner tool cache.

There are three guarded phases: fetch and verify bounded inputs, install
the pinned runtime, then execute the requested probe or isolated capture.
The source for capture is the actual marker checkout HEAD. The source parent
contains the identical viewer, packet and capture code, since the marker
adds only the request. Existing source and results remain read-only inputs.
Native packed replay inputs and partial probe reports appear in stage
artifacts. Expanded STEP and coupon files use dispatcher-owned scratch and are cleaned. Capture artifacts hold
the new capture-03 output only and retain partial images or audit on a tool
failure. Capture uses the tool's fresh sandbox-enabled headless Chromium and
commit-pinned loopback route validation. The capture preload keeps Playwright's
exact browser executable in the dispatcher-owned process group for RSS
monitoring and shutdown. Capture-03 uses Playwright 1.65.2’s packaged
Chromium headless shell 159.0.8154.6 (revision 1255). Earlier captures
retain their recorded 149.0.7827.55 runtime.

Download `mechanical-r2-summary-<run id>` for host and toolchain provenance,
admission records, dispatcher checkpoints and output logs, input verification
when applicable, and SHA-256/size for each retained stage file. Interface JSON
diagnostics up to 1 MiB per file and 8 MiB total are copied to the summary.
The index records omitted diagnostics and their hashes. The
`mechanical-r2-stage-<run id>` artifact holds the corresponding raw output.
An interface exit zero records diagnostic completion, with final verdict
eligibility false.
