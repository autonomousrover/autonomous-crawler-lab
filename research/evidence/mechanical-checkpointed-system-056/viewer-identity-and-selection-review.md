# Recorded run identity and case selection review

The earlier capture02 machine checks passed, but full visual inspection found a stale055 heading. This correction derives visible identity from the actual producing manifest, rejects a stage mismatch, and reports the selected case’s recorded native pair-query errors. Nominal056 has245 errors, three unintended overlaps and zero invalid solids. An absent error field is omitted; an empty array displays zero. These failures remain visible.

The independent task reviewer first requested changes for stale promise rejection, inventory continuation and startup selection races. The implementer added four controlled NodeVM regressions, recorded each failing before correction, and fixed the selection state. The independent reviewer then returned Spec/MethodPASS and QualityPASS on the exact corrected package. The integration owner separately ran all four tests successfully, both JS syntax checks and diff hygiene. Actual immutable nominal/summary/manifest identities were checked against snapshot3c6a9e56c2b2158010849db401d04a96ad3782e5.

Capture transport verification, local-only network routing, sandbox setting, all six cases, seven screenshots and original viewer controls remain in place. This is code and synthetic test evidence; the corrected hosted browser capture is a separate pending operation. No new native execution or physical qualification occurred.

| File | SHA-256 |
| --- | --- |
| web/mechanical-r2/app.js | 6c07dc462ced5262445895a9f361e3c89c9e61aedffd65195130015a59becccf |
| web/mechanical-r2/index.html | e251f6471b7b916cbc6df678a99d11391340fcc5955a3a026669b3aadee96e03 |
| tools/capture_mechanical_r2_system.cjs | bd965f46a0074beb56b1859e376f49cd039236d1b1dea57477669030af5aa631 |
| tests/test_mechanical_r2_viewer.cjs | 7a65b6bd348e90c9ec16df139658ccdb4ecef9db22ba2b9ea5be3ba335f578a1 |

Verification: `node --test tests/test_mechanical_r2_viewer.cjs`; `node --check web/mechanical-r2/app.js`; `node --check tools/capture_mechanical_r2_system.cjs`; `git diff --check`. The transport test itself requires the pinned Playwright environment and remains for hosted verification.
