# Assembly 056 capture transport

The retained capture-01 audit for viewer commit c6cf045e072571ba96ce8b7bd8ee935c8f248de2 records Chromium evicting a mesh response from its inspector cache before Playwright could read it. Its audit SHA-256 is c5db2cfef5154346e699c5d613e1e821a00dc10e0083fe6f048712cfa8aab012.

The capture now fetches requests on the viewer origin through Playwright with redirects disabled. It reads the response bytes before Chromium receives them, compares the complete buffer with the pinned Git blob, and fulfills the browser request with the verified bytes. The capture reports the SHA-256 of each successfully fulfilled asset. An unverified response is aborted and its error is retained in the capture audit. Service workers are blocked so they cannot bypass routing.

## Verification

Run from the lab worktree with Node v26.13.1, Playwright 1.65.2, and the existing .tools directory. The test and capture both resolve Git via PATH.

```sh
PATH="/Library/Developer/CommandLineTools/usr/bin:$PATH" \
NODE_PATH="$PWD/.tools/browser-audit/node_modules" GIT_NO_LAZY_FETCH=1 \
node tests/test_capture_mechanical_r2_transport.cjs \
  "/Users/patrick/Library/Caches/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-mac-arm64/chrome-headless-shell"
```

The initial regression invocation failed against the original capture script, which did not expose the route helper. The retained capture-01 failure establishes the original browser-level symptom. The final regression exited 0 with three verified committed responses. Chromium independently computed these two fixture digests.

| Browser response | Bytes | SHA-256 |
| --- | ---: | --- |
| Large binary | 68,157,457 | 765d25a5872a06d55736b3a5a3fafef89048462a5a3e7bc158c57d24d48e272b |
| Binary with UTF-8 BOM | 6 | 3b49f24f155205aaa26b01591886d3e95dedde2176f0fc4e152097a931a814ed |

The same run rejected a single-byte modification, a cross-origin redirect, and a direct cross-origin request. The second loopback listener received zero requests. The fixture used an isolated temporary Git object database under .tools and was removed after testing. Both scripts passed Node syntax checks, and git diff --check passed.

The review regression reproduced a skipped browser close when capture setup and the exclusive audit write both failed. The rerun verified the browser closes and both original errors are preserved. A second fault injection confirmed rejection of a redirect when API response disposal also failed. The route retains the redirect failure and records the disposal failure separately. The failed capture audit includes the separate response cleanup errors when present.

A separate exploratory regression at 94,990,028 bytes, the recorded assembly GLB size, closed the Chromium target during delivery. The cause of that closure remains unverified. The Git read limit accommodates that blob, and the browser regression establishes delivery at 68,157,457 bytes. The capture checks the assembly STEP link and renders the case meshes. The capture does not fetch the assembly GLB. This work did not rerun the actual viewer capture.

| File | SHA-256 |
| --- | --- |
| tools/capture_mechanical_r2_system.cjs | b966f1e0ee768c2e324e82ebf15ca1d8920778a9d06cf504d24bbc80d531e95a |
| tests/test_capture_mechanical_r2_transport.cjs | 90f5f2c720460d26bf5d143c820f791a7a60383903e6fd2abf1e61b5c57d969f |
