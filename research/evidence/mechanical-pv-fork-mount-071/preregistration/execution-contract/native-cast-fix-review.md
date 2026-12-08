# PV 071 native cast and pin review

**Spec PASS. Quality PASS for ordinary guarded software verification.**

The pinned namespace stub declares TopoDS.Vertex on line 55. The retained BRep stub explicitly declares BRep_Tool.Pnt_s on line 4465. The helper and independent driver observer each replace only the unsupported Vertex_s spelling, retaining Pnt_s. Reversing the two independent call replacements restores the precise old helper and native test hashes. Test assertions, methods, cases and numeric gates are therefore unchanged. The observed native v2 error occurred before wire completion. Static stub support does not qualify the binary or the remaining operations.

Reversing the two helper/test digest replacements in each authenticity file restores the exact runner and CI fixture hashes. All eleven current producer input digests match the revision and all four Python files parse as Python 3.11. The unchanged workflow/policy and external producer identity have no self-reference. V1 and v2 remain observe-only. V3 ordinary software and new zero-skip native qualification remain pending.

- helper `b14b4a8a5fa356e48818304e5142bf2b7eab4a9177e15c3a0e0d2d1f5646e466`
- native_test `b681d010c889d4337466f234ab893df9ada5c0d28cc12b6dedc07940daea1a94`
- runner `761e669ad5ff055689b00ca6e5344c3dece1cc33546d1b0a6a9a968992b7b599`
- ci_fixture `3853b81328151da1d7b8832ed1a39e5a24ae38a9386312340fb8046bb7ca70a3`

No tests, imports, network requests or native executions ran during review.
