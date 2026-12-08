# PV071 import-ownership regression — frozen source

Status: SOURCE ONLY, UNEXECUTED, pending independent review. Date:2026-12-08. The reviewed design was adopted for regression authoring only. Local admission remains DENIED. No tests, subject/native imports, package installation, network, expensive work, job submission, publication or delegation occurred. No research process, reservation, scratch directory or run handle was created.

## Frozen files and exact scope

| File | Bytes | SHA256 |
|---|---:|---|
| tests/test_mechanical_r2_pv_fork_metadata_ci_071.py | 84576 | f189f6ef46b63bce1d8bb976f34fb1e9eb25687487c891b3626d5c37fbf878f7 |
| configs/mechanical-r2/pv071-metadata-profile.json | 26972 | cc5d6bd2d64a02027b1c994195130b072802b7174affe87e231eb8f424294635 |

Only existing method test_runtime_and_recheck_enforce_exact_pins was extended. Its original 25 statements/assertions are retained as an identical AST prefix; the other nine test methods are byte-identical, and no imports outside that method changed. All ten original IDs are listed in JSON. Existing loader-environment/public-orchestration assertions are unchanged.

The inserted block is 27773 bytes, SHA256 f7cd5d7eaf1a177e8657d52e847037527f86feee04d2ae056407e0f176fa71d2, at byte offsets[42597,70370). Removing precisely that block, bounded by the JSON markers, restores the original56,803-byte test SHA c492121b2e5c440d00aa7d0fd001487a87062774d794a55887cb3c34302dfa13. No prior byte is rewritten. The profile changed ONLY fixture_recipe after test bytes froze. Replacing that field with its preserved value and encoding compact sorted JSON plus LF restores the exact26,972-byte profile SHA def99ee84fffad3226d103c2351719465c52d82cf0bb55fef07b9ab6ea235648. Both inverse checks were performed using source/JSON/hash operations.

Create-only before snapshots and source index are in .tools/pv071-import-ownership-regression-before/. No helper, reader, controller, legacy runner/test, observer test/scope, native10, policy, template or registry was edited by this assignment.

## Meaningful synthetic controls

The actual existing private helper guard is called directly. It is never replaced or mocked. A separate fixed318-name source roster and exact recipes are embedded in the test, with the independently reviewed39,253-byte FilePin-manifest SHA10ee5b69448031a32cc597b04cb86c056f9282da590e0f7b4572bd2b05b84668 asserted. Production/helper roster data is not used to generate the fixture, and hosted tests do not depend on private .tools files.

The fixture writes source text, ordinary synthetic METADATA/RECORD files and a clearly marked nonexecutable placeholder extension within its existing test TemporaryDirectory. The real stdlib PathDistribution parses these records. Only distribution enumeration/selection, import resolution and native imports are mocked. ModuleType handles, coherent spec/package/file paths and exported identity sentinels are synthetic; no native module, binary, geometry or expensive child is loaded.

Before the new positive, an absent/pre-import graph and unchanged canonical aliases (including a nested exact canonical alias) must pass. The new positive includes a different BRep public container, all direct exported identities, top-level canonical-extension attachment, root BRep wrapper attachment and explicit __version__. The initial separate-wrapper control is outside subTest: unexpected ValueError becomes self.fail, yielding one meaningful parent-method assertion failure rather than an ERROR or skip. Later positives exercise __all__ including an explicit underscore export, a public symbol deliberately omitted by __all__, default wildcard names and noncallable identity.

There are 38 individually labeled negative variants plus the pre-import source-drift refusal. They cover missing/same-size-altered/symlinked/unloaded source, module/spec/package/path/active-loader/canonical-origin mismatches, missing canonical handle, missing/wrong/duplicate ownership including the extension, row hash/size drift, export omission/substitution/extra values, equal-valued but different scalar identity, wrong parent/extension/version edges, unexplained alias, optional native-binding declaration/identity and the exact nested relative-target mismatch. Each mutation starts from otherwise-valid fixture facts; expected ValueError categories are explicit in JSON. Finally blocks assert the guard did not mutate the native graph, namespace values, sys.path/meta_path or source inventory. Scoped mocks/context managers restore the surrounding module graph.

The nested negative uses the actual47-byte source with SHA473573ff8733ca0e353c284b45f26b4683e295ad87dd40d1bb967ddd1596ce73, real synthetic owner rows and matching canonical export identities. Its TWO-dot relative target still differs from the canonical namespace. No vendor source rewrite, callback, alias injection, native waiver or cap change was added.

## Expected RED, not observed RED

The helper remains221,003 bytes/SHA4a2c545cf723b996ce1e5847055625f6f02c9d9ca4f5d6deb5cbcb76b10ac752. Its42,423-byte qualified prefix remains SHA4570acdddfa4d016c15c9ac61cb06c08d583a5986db63185ee3fcfff0236f9b8. Legacy native10 and observer17 fixtures/scopes remain unchanged. On this unchanged guard the source-valid separate BRep wrapper should fail explicitly. Predicted ordinary totals are195methods:175PASS,19existingSKIP,1parent-methodFAIL,0ERROR. These are source expectations, not test results.

Source-only validation checked AST syntax, all ten IDs, original statement/other-method equality, the independent recipe manifest, inverse test/profile bytes, current fixed-input source pins and qualified-prefix hash. No subject code was executed to validate these assertions.

## Root handoff and remaining gates

Root owns the exact one-literal controller PROFILE_SHA and reader _PROFILE_SHA rebindings to the new profile SHA cc5d6bd2d64a02027b1c994195130b072802b7174affe87e231eb8f424294635, with reversals to def99…. Helper and legacy sources must stay old for semantic RED. Independent fixture/report review comes first, followed by a root-published guarded ordinary candidate and actual retained RED verification. No implementation is authorized before that meaningful hosted failure.

Original producer A a86a7a1730d5203d3a9443772814390842b9c91e/local4a75288535197cf60eea016833e79c1d2bf32204/tree d63c0e53d84e5d77dc706cecd68677417f067fe2 is the baseline. Actual native V2 failure remains historical evidence; B1/B2 must not be retried. Source authoring does not qualify installed RECORD ownership, actual wrapper/module behavior, native capture/readiness/cleanup, observer geometry, target fit or durable retention. All engineering credit remains false.
