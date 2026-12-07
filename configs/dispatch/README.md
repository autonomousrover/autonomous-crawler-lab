# Mechanical R2 hosted dispatch

The current request modes are `interface057-probe02` on GitHub-hosted Ubuntu
24.04 x86_64 and `capture056-attempt05` on GitHub-hosted Ubuntu 22.04 x86_64.
Each uses one hosted job. Both mode policies preserve their previous limits and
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
stops the job. Keep dispatch branches and their run history to preserve this
duplicate check. The launcher selects an installed Python 3.11 or newer with
safe tar extraction from the system or runner tool cache and records the
actual executable and version. Unavailable interpreters stop bootstrap.

The interface install phase checks the runner cache for Python 3.11.15.
A cache miss uses the pinned Ubuntu 24.04 x64 archive from GitHub Actions
Python Versions. The dispatcher supervises the download with its existing
install policy. The installer verifies the complete byte count and SHA-256,
extracts to a private create-only prefix, checks that Python and its venv
resolve to that prefix, and installs the existing CAD lock. A missing private
pip uses the runtime's bundled ensurepip wheel. Provenance records the
selected source, archive pin, Python and pip versions, and venv prefix.
Each native child process searches the selected library directory first. The
installer and the separately admitted probe verify the mapped libpython
against that prefix. The runner retains its original environment.

There are three guarded phases: fetch and verify bounded inputs, install
the pinned runtime, then execute the requested probe or isolated capture.
The source for capture is the actual marker checkout HEAD. The source parent
contains the identical viewer, packet and capture code, since the marker
adds only the request. Existing source and results remain read-only inputs.
Native packed replay inputs and partial probe reports appear in stage
artifacts. Expanded STEP and coupon files use dispatcher-owned scratch and are cleaned. Capture artifacts hold
the new `capture-05` output and retain partial images or audit on tool failure.
The Ubuntu 22.04 image addresses the Ubuntu 24.04 user-namespace failure
observed in `capture-03`. Host context records the image and read-only kernel
namespace settings. In `capture-04`, Chromium exited before opening the viewer
because its singleton socket pathname exceeded the Linux limit. For execution
only, the outer controller creates a private short alias parent in `/tmp`.
The admitted child links that alias to the dispatcher's own scratch and uses
the short path for the browser-driving child. The loopback server keeps its
original temporary environment. The dispatcher monitors and cleans the real
scratch. After the dispatcher returns, the outer controller removes the alias
parent, including when the execution is failed or terminated. A hard kill of the outer controller or host cannot run Python cleanup; only the alias symlink is outside scratch on the disposable hosted runner. The capture uses a fresh sandbox-enabled Chromium profile
and commit-pinned loopback route validation. The Playwright 1.65.2 library
drives official unbranded Chromium 161.0.8206.0 from the immutable snapshot
specified in `capture056-attempt05-chromium.json`. Install verifies object
generation binding, byte length, official MD5, and exact Chromium branding
and version. The summary keeps the verified archive SHA-256 before extraction
or execution, records the observed version output when available and records
the executable SHA-256 after successful verification.
The preload keeps the exact browser executable in the dispatcher-owned group
for RSS monitoring and shutdown. The seven-image audit verifies browser
compatibility during execution. Prior captures retain their own tool versions
and outcomes.

Download `mechanical-r2-summary-<run id>` for host and toolchain provenance,
admission records, dispatcher checkpoints and output logs, input verification
when applicable, and SHA-256/size for each retained stage file. Interface JSON
diagnostics up to 1 MiB per file and 8 MiB total are copied to the summary.
The index records omitted diagnostics and their hashes. The
`mechanical-r2-stage-<run id>` artifact holds the corresponding raw output.
An interface exit zero records diagnostic completion, with final verdict
eligibility false.
