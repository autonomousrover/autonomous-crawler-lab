# PV 071 guarded native CI test-only review

**Spec PASS. Quality PASS for guarded initial RED.**

The eight tests assert absence of the new runner before import. The prospective workflow is source text only. Producer A and its single-workflow-change push B have distinct tree identities. The branch, subject, parent, repository and event constrain the exact created push, with no embedded execution SHA or default-branch dispatch dependency. Fixtures check input/workflow drift and runtime discrepancies before dependent work.

The contract requires two serial check/locked-run pairs under the existing native070 policy and leaves the shared state, cache and scratch mechanism intact. Retained toolchain accounting is explicitly outside scratch. The test phase must run under the verified private interpreter with required native mode and a 240-second child bound. Exactly ten individually reported successes are required. Failed/partial output is preserved and the terminal manifest is compact and hash-linked.

These mocked process/admission fixtures specify orchestration, not real host capacity or timeout mechanics. In implementation review, check actual default-shared launcher commands, receipt authenticity, child termination/reaping and full log preservation. Only observed hosted CI can qualify the native test subset. C00–C09, collector persistence and physical fit remain outside this gate.

- Test `f7a90d1e3c67d0dcbf81191c1aee7c17dbaf27810c6a565fb199453620b60745`
- Contract Markdown `af4867ccd200359fc7f4d111fde3d84b9525ad83afdd214b3abeba2d9d1b69a1`
- Contract JSON `91e51762518f9c9e82a637abe5b4b6ea57ff5ad4bb5028acea4ca24510bfc227`
