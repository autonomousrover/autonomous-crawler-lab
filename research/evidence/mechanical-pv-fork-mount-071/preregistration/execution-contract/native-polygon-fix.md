# Native polygon seed and closed-wire fix

**Source candidate only. The first native CI failure remains preserved; no new tests or native job ran here.**

The old guard required a new edge after the first point. The corrected code verifies the actual first vertex and its coordinate, with the expected seed/no-edge status. The next three additions must each create a real edge joining the prescribed corners. Closing must create the real last-to-first edge.

The actual wire must then be valid and closed, with exactly four distinct edges and native vertices. Native coordinates must equal the four prescribed points; the four expected adjacency pairs must form one connected cycle. No builder LastVertex query occurs after Close. Private observations record each ordinal and the resulting native wire proof.

Only `_rectangle` and two existing lazy binding imports changed. AST comparison confirms every other function and module-level constant is unchanged: public API, dimensions, winding, plane, prism vector, material threshold and no-healing rules stay intact. The ten native tests remain byte-identical (`9525ef7b…`). The complete source diff and hashes are in the JSON handoff.

The candidate helper is32,424bytes, SHA `adef5cbd721d5fd0f18941a3c1f16c3547f1bfb8b45c37883ca1ad7f926cd4a1`. It still needs independent source review and actual native qualification. Root owns the literal authenticity-pin updates in the CI runner and eight-test fixture, preservation of prior source/contracts, ordinary hosted GREEN and a **new** immutable A/B qualifier. Old execution218945…/run47979026169 must never be retried or reused.

Only source edits, reads, exact arithmetic, AST comparison and hashes occurred locally. No helper import, tests, CAD, install, network, downloads, jobs, delegation or cleanup ran. Local admission remains denied. The fix does not qualify C00–C09, integrated fit, hardware or the original goal.
