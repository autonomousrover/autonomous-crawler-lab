# Assembly 056 capture transport review

## Spec and method — Pass for the scoped transport change

The retained capture-01 audit matches SHA-256 `c5db2cfef5154346e699c5d613e1e821a00dc10e0083fe6f048712cfa8aab012`. It identifies Chromium inspector-cache eviction and does not identify the failing response URL. The new route reads the API response outside that inspector cache, checks the complete bytes against the pinned Git tree, and fulfills Chromium with those bytes. The route rejects redirects before following them, aborts off-origin HTTP requests, and blocks service workers at context creation. This is an HTTP transport check for the committed replay, with a fresh sandboxed headless context.

The diff preserves the six recorded-case checks, adverse battery identity and download checks, nominal battery inspection, rendered-change tests, inventory controls, mobile checks, and exclusive output paths. The viewer reads committed case meshes. The assembly GLB appears as a link and falls outside the browser workload of this capture. The owner's headless regression establishes successful delivery up to 68,157,457 bytes and exact binary preservation, plus rejection of a tampered body, a cross-origin redirect, and a direct cross-origin request. The exploratory 94,990,028-byte closure has an unverified cause. No actual 056 replay was run in this review. The transport result does not establish native acceptance or physical qualification.

## Quality — Changes requested for failure cleanup

- **Critical.** None.
- **Important.** `tools/capture_mechanical_r2_system.cjs:137` writes the exclusive audit file before closing Chromium. If the write rejects, execution skips browser cleanup and the write error supersedes the capture failure. A mocked setup failure followed by an audit write failure produced `{"browserCloseCalled":false}`. This behavior predates the transport change. Put the close in a nested `finally` so cleanup runs after both successful and failed audit writes.
- **Minor.** `tools/capture_mechanical_r2_system.cjs:38` awaits response disposal in a `finally`, so disposal rejection can supersede the concrete byte or HTTP error when both occur. Record the original failure before disposal, or otherwise preserve it when cleanup also fails.
- **Minor.** The regression assumes a pre-existing `.tools` directory, and its Git writer hardcodes the Command Line Tools installation path while the production reader uses Git from `PATH`. The documented lab invocation satisfies both prerequisites.

I independently matched the two reviewed script hashes, ran Node syntax checks and `git diff --check`, and reproduced the cleanup finding with a mock that opened no browser and wrote no files. I used the owner's supplied headless regression result and left the reviewed files and retained evidence untouched.

## Round 2 final review

**Spec and method — Pass. Quality — Pass.** The revised capture attempts browser close even when the exclusive audit write fails. The capture and write errors are preserved in the aggregate when close resolves. The route records response-disposal errors separately and preserves the request failure. Both scripts now resolve Git via PATH, and the test documents the existing .tools prerequisite.

I independently ran the two focused fault controls from the revised regression without launching Chromium. Both passed, as did the syntax checks and git diff --check. I matched both revised script hashes recorded in the owner report and verified the retained capture-01 audit checksum. The owner reran the full headless regression. No actual 056 viewer replay was run during this review.

No critical or important findings remain. A simultaneous browser.close rejection could still supersede an in-flight exception at CLI exit. The browser close attempt occurs, the CLI exits nonzero, and any successfully written exclusive audit is retained. This is a minor residual error-reporting limitation.
