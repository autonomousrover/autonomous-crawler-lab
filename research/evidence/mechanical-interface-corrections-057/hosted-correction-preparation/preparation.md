# Hosted prerequisite correction

The dispatch implementation is based on lab commit `ebc2b0c23ecfbdcf391e11123c0f7002f0f15f94`. The existing probe01 (run 47707789050) accepted its first-push history and stopped before inputs when the exact runner-cache Python was absent. Capture03 (run 47707789148) admitted inputs and installed its tooling, then the browser failed with `No usable sandbox` before any PNG. Its installed executable identified itself as Google Chrome for Testing. Both receipts and prior runs are retained.

- `interface057-probe02` runs on GitHub-hosted Ubuntu 24.04 x86_64. An existing Python 3.11.15 cache entry is checked during the admitted install phase. When missing, the installer streams the exact 92,521,776-byte upstream Ubuntu 24.04 x64 release asset into job scratch, verifies SHA-256, and extracts into the create-only private `toolchain/Python/3.11.15/x64` prefix. The installer checks runtime identity, pip, private relocation, venv base and existing dependency lock. It records the selected source before installation and actual identity and lock metadata after the corresponding steps. The upstream setup script is evidence for the archive layout and symlinks. The installer uses the bundled ensurepip wheel when the private runtime requires pip.
- `capture056-attempt04` runs on GitHub-hosted Ubuntu 22.04 x86_64 and writes only `research/evidence/mechanical-checkpointed-system-056/capture-04/`. Playwright 1.65.2 is the automation library. The browser is official unbranded Chromium 161.0.8206.0, snapshot 1763926, source 36f1592288604a916bf174e9b85db2660b819035, object generation 1796591707931484. A committed pin carries the official checksums and size. The install verifies size and MD5, records observed SHA-256, verifies the executable version label, and keeps it in private tooling. Read-only kernel namespace context and actual image/version are summarized. Playwright requires the Chromium sandbox, a fresh temporary profile and commit-pinned loopback. No host security settings are written.
- The new policies are byte-for-byte copies of their predecessor mode policies. The workflow retains exact first branch pushes, run attempt one, anonymous complete branch history and request-only source binding. It selects an existing system or runner-cache Python 3.11+ for orchestration. Earlier dispatch branches and results are evidence for the prior modes.

## Pure verification

Research Workflow v0.8 admitted and completed local job `correct-hosted-prereqs-pure-v8-01` using its default shared state and exact interpreter `/opt/homebrew/bin/python3.11`. The check measured 23,611,473,920 disk bytes and estimated 9,448,928,051 available memory bytes. All 23 pure regression tests passed. Dispatcher checkpoint and output log are at `~/.local/state/autonomousrover-dispatch/jobs/correct-hosted-prereqs-pure-v8-01/`. The exit code was 0 and the recorded scratch directory was removed. `git diff --check` and Bash syntax validation passed. The suite uses fixture archives, fake executable selectors and synthetic Node children. The local verification did not involve native package installation, browser binaries, browser launches, or CAD.

## Controller handoff

Review the scoped test, workflow, config and dispatch-tool changes. Freeze a reviewed source parent, check the exact request-only marker diff and absence of each new branch and its hosted history, then register each authorized first push. Inspect the new run IDs and terminal receipts before drawing conclusions. Ubuntu 24.04 runtime relocatability and Ubuntu 22.04 Chromium sandbox/CDP compatibility remain pending hosted evidence. Keep failures and partial receipts. Actual interface output is diagnostic and actual capture acceptance requires the seven-image audit.

## Independent review corrections

Both review findings were addressed. The Chromium install writes a create-only
`chromium-archive-acquisition.json` immediately after generation-bound size and
MD5 verification. The observed SHA-256 survives later extraction and version
failures. When the version command returns, a separate receipt records its exit
code, expected version label, and observed output.

The private and cache native paths prepend the selected lib directory to each
native child's loader environment. Python identity reads Linux process maps
and requires the exact mapped libpython under the selected runtime. The same
child loader scope covers ensurepip, venv creation, package installation, pip
check, lock verification and the later admitted native probe. The probe reads
successful install provenance and rechecks its venv, base and mapped library
before executing. The orchestration environment and runner cache stay intact.

Pure verification `correct-hosted-prereqs-pure-v8-02` was admitted and executed
26 tests. Its only failure was an incorrect mock assertion of the Python
subprocess argument shape. The actual invocation and scoped environment
matched the design. The assertion was corrected after preserving the failed
checkpoint and output. The supervisor removed scratch. Hosted execution
remains contingent on the next package review and controller checks.

The controller authorized pure verification `correct-hosted-prereqs-pure-v8-03`
after the assertion-only correction. Fresh admission used the same installed
v0.8 shared state and default policy. All 26 tests passed in 0.818 seconds, with
exit code 0 and scratch removed. The terminal checkpoint and log are at
`~/.local/state/autonomousrover-dispatch/jobs/correct-hosted-prereqs-pure-v8-03/`.
The earlier failed pure attempt remains available under its own ID. Actual
hosted native and browser behavior remain pending.
