# Stage 070 capture test interface

Five Python route methods verify the fixed capture selector at index 20, exact first-push request and authenticated history scope, single six-asset manifest, static-only hydration and failed audit handling. The expected constants are `PCB8_LOCAL_TRIM_REPLAY_MODE`, `PCB8_LOCAL_TRIM_REPLAY_MANIFEST`, and `PCB8_LOCAL_TRIM_REPLAY_MANIFEST_SHA256`. The dispatcher continues through the existing manifest loader, replay asset validation, guarded capture phases and audit validator.

Four Node tests exercise the existing `captureReplays` API with 070 browser doubles and the frozen real viewer script with a DOM and fetch double plus Web Crypto. They require reset and fresh proof per viewport, preserve completed desktop evidence after failed mobile proof, and test same-length near-EOF mutation. The viewer script test confirms the entire 47,775-byte response reaches SHA-256 and uses no-store and redirect-error fetch options. There is no browser evidence from these fixtures.

Python 3.11 AST parsing, Node syntax and diff whitespace checks passed. Hosted test-only RED is pending. The current driver rejects 070 interactive proof, and the dispatcher lacks mode 20. Production sources and frozen assets were kept unchanged.
