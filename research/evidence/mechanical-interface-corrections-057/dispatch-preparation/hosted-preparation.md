# Hosted dispatch preparation

Prepared the two bounded hosted entry points and removed the two automatic
legacy PR triggers. No hosted request, commit, dispatch, checkout expansion,
dependency install, CAD operation or browser capture ran locally or remotely
during this stage. The executing Ubuntu runner still needs to observe and
admit its own resource capacity against the committed policy.

The authorized local dispatch reservation hosted-dispatch-pure-tests-v8-01
used the installed 0.8.0 launcher, its default policy and default shared host
state. The command was python3 -B -m unittest tests.test_mechanical_r2_dispatch -v
under Python 3.15.2. All six tests passed. The terminal checkpoint and output
log live under ~/.local/state/autonomousrover-dispatch/jobs/hosted-dispatch-pure-tests-v8-01/.
The second reservation hosted-dispatch-pure-tests-v8-02 ran the same command
with eight tests, including mocked 30-blob input discovery and a synthetic
Node process-group comparison against the detached baseline. It passed.
Both owned scratch directories are gone. Ruby parsed all three affected workflows.
Git diff --check passed for the tracked workflow edits.

The interface policy leaves 6 GiB disk and 2 GiB memory above the reservation,
with 4 GiB RSS, 1.5 GiB scratch and 12 minutes per guarded phase. Capture
uses the same floors, 2.5 GiB RSS, 1.5 GiB scratch and 6 minutes per phase.
The dispatcher runtime monitors disk floor and process group. The interface
module writes expanded STEP to a private durable-output sibling, which the
coordinator cleans. The artifact filter excludes that sibling even on an
interrupted workflow. No capacity values are substituted for runner telemetry.
Hosted compatibility of sparse object fetch, native runtime, and sandboxed
Chromium is unverified until the corresponding authorized workflow executes.

For the integration owner, the exact marker and request protocol is in
configs/dispatch/README.md. The next step is review of the source and policies
before committing and pushing any separately authorized request marker.

Pinned Playwright 1.65.2 coreBundle.js SHA-256 is
874451b4e7acf90cda4330be42db2259c9e5036c22150f18016f04768434234c.
Its POSIX launcher explicitly sets detached:true and force-closes with a
negative PID. The hosted-only preload (SHA-256
ee5b3910a3a65bc4180c8a7a5e609bcd676149ef022c51bc3bb564ddb5c3a627) keeps the
exact executable child in the dispatcher group, redirects its own
Playwright force-close signal and leaves unrelated spawn/kill calls alone.
Capture-03 uses the Playwright-managed Chromium headless shell
159.0.8154.6 (revision 1255). This deliberately differs from the earlier
capture's 149.0.7827.55. The installer verifies the package pin and the
executable's version. The capture acceptance check independently verifies
the audit's browser version.

## Prepared file digests

```text
04845d5cb4c21858a9696c2ab8b66ee59c6294615c2b128eda6301217e391cfd  .github/workflows/mechanical-r2.yml
e392f5d709b13007fd3cf1d1d825440b240e7c1dd5e22118ff37d605261b2e41  .github/workflows/mechanical-r2-probe.yml
d065068efbd5c334fa119242234865c5305967dbd22526503e6d04ebc00dbd94  .github/workflows/mechanical-r2-dispatch.yml
919f8220d53cceb57d99990c31346c686d39c5d14ee6443e1ecfc03b703fb323  configs/dispatch/README.md
43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575  configs/dispatch/capture056-attempt03-policy.json
19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a  configs/dispatch/interface057-probe01-policy.json
dd796fd1b1afef5dec270e15f8917382d4f5f48a81761d3a4cda870af606fa4d  tests/test_mechanical_r2_dispatch.py
d17c32aa622bae72927ea9e667d5dbcdc6d47b09fdbb0898e52c02ea8b7e785a  tools/dispatch-mechanical-r2/hosted_dispatch.py
0282e070bd96aac9b76f7589aaaa4653ccb3a3f13f8aa34aaba8271e94c0d81f  tools/dispatch-mechanical-r2/serve_committed_tree.py
ee5b3910a3a65bc4180c8a7a5e609bcd676149ef022c51bc3bb564ddb5c3a627  tools/dispatch-mechanical-r2/owned_browser_group.cjs
a989f70372398f53dd729a994ff3f30a2e474cadacf81eb76ff5a57f3e853bb9  tools/dispatch-mechanical-r2/vendor/provenance.json
517c65631de83c6cda2888d627b73a36398658af0cdf1cd1ef61271d9ef1f604  tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py
0e6312ae6049c494d58259f9f1ae59d29ccbc5a18b636dd122aa3581ee4c3398  tools/dispatch-mechanical-r2/vendor/references/dispatch-policy.json
```

## Revision 2

The workflow now accepts only a first-attempt push creating the exact branch.
A read-only unauthenticated public GitHub API check requires the current run
to have the exact marker SHA and earliest workflow run ID in complete branch
history. The receipt records the UTC time, run IDs and response-page hashes.
Missing, inconsistent, oversized or unavailable history ends execution
before input fetch or admission. Keep branches and run history for the
duplicate guard. The controller independently freezes and checks the approved
parent, one-file request diff, exact marker, new remote branch and absent prior
runs before issuing the sole approved push. No new credential permission
or persistent external mutation is used by the workflow.

The system Python supervises the phase chain. The interface diagnostic
requires the exact cached Python 3.11.15 before any expensive phase and uses
that executable to build the admitted virtual environment. Capture uses the
host system Python for orchestration and retains the staged pinned Node
and Playwright headless shell. The probe puts both uncompressed assembly
and coupon STEP temporaries in dispatcher-owned TMPDIR. Both cleanup
regressions use synthetic data, including a fake CAD coupon import failure.
The index covers only the selected raw upload tree. Interface summary JSON
copies are limited to 1 MiB per file and 8 MiB in total, with omission reasons
and hashes retained in the index.

Local reservation hosted-dispatch-pure-tests-v8-03 succeeded under the
installed v0.8.0 launcher and default shared state. The command was
/opt/homebrew/bin/python3.11 -B -m unittest tests.test_mechanical_r2_dispatch tests.test_mechanical_r2_interface_probe -v.
Its terminal checkpoint and full output.log are in
~/.local/state/autonomousrover-dispatch/jobs/hosted-dispatch-pure-tests-v8-03/.
The owned scratch directory is gone. YAML parsing, Python 3.11 parsing,
Node shim syntax and tracked git diff --check also passed. There was no
live GitHub API call, dependency install, CAD, Chromium capture, hosted
run, marker, commit, or push.

### Revision 2 file digests

```text
04845d5cb4c21858a9696c2ab8b66ee59c6294615c2b128eda6301217e391cfd  .github/workflows/mechanical-r2.yml
e392f5d709b13007fd3cf1d1d825440b240e7c1dd5e22118ff37d605261b2e41  .github/workflows/mechanical-r2-probe.yml
c074927b8a30ef9a2d305bd6bd5bdc38f7a85c906d44f9bf203101da27985b04  .github/workflows/mechanical-r2-dispatch.yml
fd524cf8b80b31819e1fea569be9be748b20b1393afb1d9ad6a99be2f063cc41  configs/dispatch/README.md
43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575  configs/dispatch/capture056-attempt03-policy.json
19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a  configs/dispatch/interface057-probe01-policy.json
3f2bf619e9f5d15a329d93e813958444811609b2bce6855b914f3798da411244  configs/dispatch/research-history-policy.json
32233749627be1c40cab7ef4d73765abcd776835bc2b67f77cd15e0eb8071f08  tools/dispatch-mechanical-r2/hosted_dispatch.py
0282e070bd96aac9b76f7589aaaa4653ccb3a3f13f8aa34aaba8271e94c0d81f  tools/dispatch-mechanical-r2/serve_committed_tree.py
ee5b3910a3a65bc4180c8a7a5e609bcd676149ef022c51bc3bb564ddb5c3a627  tools/dispatch-mechanical-r2/owned_browser_group.cjs
a989f70372398f53dd729a994ff3f30a2e474cadacf81eb76ff5a57f3e853bb9  tools/dispatch-mechanical-r2/vendor/provenance.json
517c65631de83c6cda2888d627b73a36398658af0cdf1cd1ef61271d9ef1f604  tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py
0e6312ae6049c494d58259f9f1ae59d29ccbc5a18b636dd122aa3581ee4c3398  tools/dispatch-mechanical-r2/vendor/references/dispatch-policy.json
c38b382231ca6b2f1ad5b8ace7c5ddf45ecd32808aac5a5c516b75cf21b0169c  experiments/mechanical_r2_interface_probe.py
a72859d0d8d641cf196f533021fdeb90b14899b7958bb70db9a8daf5f733c166  tests/test_mechanical_r2_dispatch.py
b95aea4a2cb764efc781e6885bf508573613f446fddbfd3ea4b5f7289aec9d31  tests/test_mechanical_r2_interface_probe.py
```
