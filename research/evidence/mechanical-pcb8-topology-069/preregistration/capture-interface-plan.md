# Private 069 interactive replay capture plan

Plan only. This route captures the already-failed scientific run 47899067762. No geometry is reconstructed and no native 069 scientific gate changes. Wait until the exact five visual assets and their presentation source have been committed before a test-only capture route publication.

## Fixed scope

Use mode `capture-pcb8-topology069-attempt01` at index 18. Keep the first 18 modes in their current positions. Register one replay for `mechanical-pcb8-topology-069`, historical native run 47899067762, fixed desktop image `069-desktop.png`, mobile overflow check for suffix 069, and representative filter `Failed E5 criterion`. Freeze expected rows, actual viewer hashes, three source links, viewport and control fields against the visual source. Serve the viewer trio replay.html, data.json and summary.svg and only these three literal attempt01 raw paths, in order:

| Raw file | Bytes | SHA-256 |
|---|---:|---|
| band-0-entire-tray-intersection-census.json.gz | 7202 | c0511ee90f3d5ff74b77cfba2abfb6b1cbfaa892f8e22b0dcc7943b94d8edb9a |
| manifest.json | 9982 | 18258a7098f1b8fc811f0d7315d026f5f3ece8fa32ac10f5611feeda9e0dad9b |
| result-index.json | 3688 | 51ec2c312fbcdbcd69d453549692f857d23fbd16641389fd13dfd3707f8a1c9b |

The raw subtotal is 20,872 bytes. No other ZIP, gzip, BREP or native dependency is served. For the Python manifest path predicate, keep the common suffix rule and admit the one exact 069 gzip row only under the new mode. The committed-tree server already assigns `application/gzip` to .gz without Content-Encoding. Preserve bytes as stored; the viewer proves the gzip stream itself with WebCrypto.

Add the exact new ref to the workflow runs-on Ubuntu 22.04 alternatives, which otherwise default to Ubuntu 24.04. Extend only that ref’s scoped token, first-push selector and stage upload path. Keep the existing Ubuntu 22.04 runtime, fixed unbranded sandboxed Chromium and pinned Node/Playwright browser stack, capture policy SHA-256 43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575, exact first-push token-scoped history and three v0.8.0 fresh check/run phases with default shared state. Full stage upload remains always-on with partial failure receipts. No Chrome, browser fallback, service-worker bypass or local capture.

## Minimal proof API

Add one optional per-replay manifest key `interactive_proof` containing exactly `{path, bytes, sha256}`, byte-identical to raw_fetch_inputs[0]. The key is mandatory for the exact 069 mode/stage/run and forbidden for earlier modes. The Python loader binds the literal manifest SHA and exact gzip record, ordered raw paths and six full source records. The Node driver checks the same association before launching Chromium. Selectors stay literal in driver code. The frozen manifest cannot prescribe arbitrary click selectors, URLs or scripts.

The visual contract asks for visible `#verify-proof` and `#proof-status`; start at `data-state=idle`. The button handler actually fetches the exact gzip with redirect error and cache disabled and computes SHA-256 with browser WebCrypto, then sets `data-state=verified` plus actual `data-bytes` and `data-sha256` only on verified success. Fail with `data-state=failed` and a visible message. Freeze concise exact verified text in the visual contract once available. Generic replay readState, native run link, static raw links, representative filter and reset remain unchanged.

The existing verified-assets array is deduplicated by path. It cannot establish a fresh click-triggered fetch. Add a per-context counter or journal for GETs with matching source header, status, URL and byte proof, separate from that array. Increment only for the verified route path when fulfilling verified bytes and keep routing errors fatal. After initial readiness, direct static prefetch, filter and reset have settled, assert that proof status is visible and idle and no request is in flight for that path. Take the pre-click counter, click via Playwright locator, then wait boundedly for terminal proof state. Require visible verified status, exact bytes/digest, no navigation/new error and exactly one newly verified exact gzip GET in that context. A stale status, synthetic evaluate fetch instead of a click, no fresh GET, wrong URL/headers/body, failed proof, multiple post-click GETs or proof timeout fails before PNG. The page and two controls use independent fresh contexts. Verify proof in both desktop and mobile; capture the single desktop PNG after success with the verified proof visible. The mobile context retains overflow and image-free proof. No externally navigated source links or extra PNG.

The 069-only desktop and mobile control rows both get `interactive_proof: {path, bytes, sha256, status: "verified", verified_requests: 1}`. Keep older rows byte-for-byte schema compatible. Python `verify_replay_capture` requires the exact expected proof for both rows and continues checking verifiedAssets, source/head, historical run, PNG bytes and filter/reset. Failures retain capture audit plus any valid prior output through the existing stage wrapper. This records observed replay behavior and archived evidence identity, not native scientific qualification.

## Test-first ownership and next step

- Route tests in `tests/test_mechanical_r2_dispatch.py`: additive index 18 and older prefix, exact Ubuntu22 first-ref selector/token set/capture policy and guards; pinned one-replay/six-assets manifest and limited gzip rule rejecting legacy or adjacent paths, reordered/tampered raw records or unrecognized proof metadata; static-only hydration, alias/phase routing and exact desktop/mobile proof validation. Start with no 069 route and hold workflow/driver changes until hosted RED.
- Optional proof driver tests in `tests/test_mechanical_r2_replay_capture.cjs`: extend the existing fake Playwright context with observable click, idle/success state and verified route fetch count. Positive asserts real click and one fresh verified gzip in each context before image. Negative cases cover stale verified text from generic prefetch, missing button fetch, incorrect DOM bytes/hash, duplicate fetch and route hash mismatch. Assert old plans do not click anything and keep existing audit schema. Confirm context/browser cleanup and retained failed audit by existing mechanisms. These are pure tests, not WebCrypto/native runtime proof.
- Future production owner should take only the matching dispatcher/workflow or driver module. Root owns the fixed manifest and policy bytes, publication, further hosted GREEN and the separate one-shot capture controller. Visual worker owns the viewer/figure/data and confirms the visible proof contract. No test/source/config or controller exists for this mode from this assignment.

Next checkpoint is exact display commit plus raw/viewer size/SHA freeze and confirmed DOM contract. Only then authorize test-only work and actual hosted RED.
