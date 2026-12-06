# Research history CI dispatch review

Baseline `9455ae4fc7cf4f9d3a30a3787c5209e8854e97e2`. Reviewed package SHA-256 `ed9a9beee0f65b30d992d153292eaf7286b49d64b5a7af9afe21ef9a9cb155ac`.

## Spec and method

**Changes required.** The workflow drops `CRAWLER_DOCS_REPO`, and `validate()` only passes the Docs path to the standalone audit after running the research unittest suite. `tests/test_research_history.py:14–17` reads the environment variable or looks in the sibling `autonomous-crawler` checkout. The guarded hydration creates `.reference/autonomous-crawler-docs` in the Lab checkout. On a clean hosted runner the historical unittest errors, which stops the standalone audit and site build. Set the pinned Docs checkout path in the environment inherited by the unittest process.

The installed and vendored v0.8 launcher and base policy match byte-for-byte. Each host phase uses a fresh check and locked run with the same reviewed policy path and default shared state. The checkout targets the event SHA, which is GitHub's merge SHA for a standard pull request event. Hydration verifies Lab HEAD, fetches full histories under admission and resolves and verifies Docs main's captured SHA. The planned hosted canary still needs to verify historical object reachability and actual capacity and runtime.

## Code quality

**Changes required.** The new validation fixture stubs the command runner and checks fail-fast behavior but never asserts the original Docs environment contract. Add an assertion that the research discovery subprocess sees the hydrated Docs checkout path so the missing environment cannot regress unnoticed.

Read-only local review. No build, browser, CAD, network checkout, dispatcher reservation or hosted run. The preparation record reports six passing pure tests. Those tests were not rerun for this review.

## Revised package

Package SHA-256 `47b335668b68a4390e08d243726bbe2c15939de05fafcd92dc602589a0315a13`. The revised script and test hashes match the review handoff.

**Spec and method pass.** Validation now resolves the hydrated Docs path, verifies the pinned HEAD and passes the absolute path as `CRAWLER_DOCS_REPO` in the copied environment inherited by every validation subprocess. The checkout, admission, policy and evidence paths match the first package.

**Code quality passes.** The regression test intercepts the subprocess invocation and checks the research discovery environment. It verifies the hydrated path overrides a stale parent value, that unrelated environment entries survive and that the parent value is preserved. The existing audit failure test still checks that failure stops the build.

The preparation handoff reports seven passing pure tests under `research-ci-pure-tests-v8-03`. This review compared the exact packages and matching source hashes. Hosted capacity, historical object reachability, validation and site generation remain pending the hosted canary.
