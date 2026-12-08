# PV071 native cast correction — frozen source candidate

Changed exactly one helper call at line 444: `TopoDS.Vertex_s(vertex)` to `TopoDS.Vertex(vertex)`, as supported by the exact-version namespace stub and the retained native failure. `BRep_Tool.Pnt_s` stays unchanged. No other helper bytes, imports, geometry, thresholds, public APIs or wire-proof conditions changed.

The helper is 32,422 bytes, SHA256 `b14b4a8a5fa356e48818304e5142bf2b7eab4a9177e15c3a0e0d2d1f5646e466`. Reversing the single call restores 32,424 bytes and SHA256 `adef5cbd721d5fd0f18941a3c1f16c3547f1bfb8b45c37883ca1ad7f926cd4a1`. Both versions parse as AST and their import ASTs are identical. This is static verification only.

Root owns the separately versioned native-test probe correction and helper/test authenticity pin revisions. No tests, runner, workflow, registry or prior reports were edited by this assignment. Independent review, ordinary hosted GREEN and a fresh immutable A/B native qualifier remain required. The old failed native branches are permanently observe-only. Native correctness, C00–C09 evidence retention and target fit remain unqualified.

Local admission stayed DENIED. No tests, native imports, installation, network operations, children or jobs were started; there is no new execution handle or cleanup work. Exact receipts, reversal proof and recovery step are in [the fix JSON](pv071-native-cast-fix.json); source diagnosis is in [the diagnosis](pv071-native-cast-diagnosis.md).
