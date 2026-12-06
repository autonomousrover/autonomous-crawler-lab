# Native wire-guide construction and retained assembly

## Question
Can every source-defined guide be constructed validly in its installed frame and support the six complete assembly and service screens?

## Hypothesis
Constructing each parent and its retained features in one parent-relative coordinate frame, then applying a checked rigid placement, should preserve the declared geometry while avoiding the coordinate-sensitive native cut observed in054. This remains a hypothesis until the shared production operations pass individual native tests and a separate frozen whole-assembly run. Do not add a special case for one guide or relax any validity, wall, retention, collision, service or export requirement.

## Inputs and assumptions
Retain the approved one GEA352S60X6GT 3500 mAh 2S pack, the 310 × 210 × 210 mm nominal enclosure and original roof/mast/antenna/chassis intent. Keep JP201 open and charging disabled. The preserved [054 descriptor](../../configs/mechanical-r2/system-placement-054-freeze.json) hashes to `6e1419fb3e0bb34b2d8a3c7a703d709a50bf95b133871d3e1ea8d09c756836d3`. The draft055 descriptor (`b6790901cd051e741b01b738eb16b39fb3c097c951f76f87a17142d412be38ff`) retains every physical input of054; only its stage identity differs. No frozen execution protocol or whole-project result exists yet. All earlier material, joint, preforming, frame-motion and donor assumptions remain conditional.

## Procedure
First diagnose standalone source-defined guides in original order with shared and fresh cutters, and in installed versus parent-relative coordinates. Record guide identity, source fields, shape validity, volume/bounds and operand bytes. Separate byte/flag changes from demonstrated geometry or tolerance changes. Extend individual coverage to every operative post, resin band and fused parent. Validate rigid placement, inverse placement, unchanged source dimensions and final world geometry. These are component fixtures, not a whole assembly or project solve.

After correction, obtain independent source/method review and full native fixture evidence. Then freeze all committed055 inputs, exact tools and the same six cases before one explicit execution. The requested output will be a fresh `results/mechanical-r2/055-run-01`. Preserve any failed or interrupted execution and use a new ID for a changed executed revision.

## Observations and raw results
The [054 attempt](../../results/mechanical-r2/054-run-01/manifest.json) passed independent descriptor coverage but stopped in native guide construction. No complete assembly or case result was produced.

The [isolated diagnostic](../evidence/mechanical-native-guide-055/development-checks/1782375-world/acquisition.json) at source `1782375e92636da3d40ff55a2ac5563681be5b16` constructed465 individual guide posts in145.5947708 seconds using1,449 cached tools. Only `retainer/158`, anchored to `J1515/J1515-tray`, failed. Its15-cutter Boolean repeated the failure with fresh world-coordinate tools. Each cutter separately and prefixes1–14 were valid; the full cut produced three invalid pieces. This excludes shared-cache reuse as a necessary cause for that failure.

Using the same source geometry relative to the parent origin `[115,83,79]` mm produced one valid200.07993619610653 mm³ solid, also valid after placement back into world coordinates. The fresh-parent operand byte check stayed unchanged; the world check did not. This establishes a numerical-coordinate dependence for the isolated operation, not a physical dimensional correction or proof that all production operations now succeed.

## Later component evidence before freeze

The [15ca65b placed-parent checkpoint](../evidence/mechanical-native-guide-055/development-checks/15ca65b-placed/placed-guides.json) passed all15 separate parents,465 posts,603 eye witnesses and603 resin tacks, including480 complete-native-material checks (465 posts plus15 substrates). Exact rigid placement, inverse placement and state guards passed. The retained [raw transcript](../evidence/mechanical-native-guide-055/development-checks/15ca65b-placed/raw-job-log.txt) also records jacket failures and a malformed negative fixture; this checkpoint is not a passing full suite.

The whole-wire compound query was not a reliable jacket containment operator at joins. The corrected check binds each exact source sector to its actual existing native child, sums all deficits under the original1e-7mm³ limit, retains the0.05mm jacket and verifies the complete compound and children unchanged. It does not rebuild a replacement carrier, search neighbors, take a minimum or grant a fallback. The [source-owned join diagnostic](../evidence/mechanical-native-guide-055/development-checks/15ca65b-joins/acquisition.json) passed28join sites, separate from full-population acceptance.

The [probe phase diagnostic](../evidence/mechanical-native-guide-055/development-checks/deafb6f-probes/probe-state-diagnostic.json) isolated exactly three original state changes across45phases: the newly constructed inner probe root `Free` flag becomes false during intersection. All actual source/child states, original placements, orientations, raw tolerances and other flags stay exact. Independent serialization copies introduce tiny placement drift and are not used as proof of original identity. The correction initializes only the owned fresh inner jacket probe before its baseline; no postquery exception or source mutation is allowed. The [native initialization proof](../evidence/mechanical-native-guide-055/development-checks/e681f55-owned/jacket-probe-initialization.json) passed all three radii and nine common/direct queries with exact binary and raw state equality.

The native bounds query now uses optimal bounds without triangulation and with unchanged native entity tolerances. The original1e-6mm placement-residual gate remains. Standalone parent/move/omission and corrected bounds fixtures passed. Full corrected native fixture coverage and independent review are still pending; no055assembly, six-case outcome or manufacturing export is claimed by these component records.

The [e681f55 complete component checkpoint](../evidence/mechanical-native-guide-055/development-checks/e681f55-placed/acquisition.json) subsequently passed all15parents/465posts/603eyes/603tacks,480full-native-material checks and164wires/603jacket sites. Every actual wire and child remained valid and exactly unchanged; maximum recorded jacket deficit was1.32783e-13mm³ under the unchanged1e-7mm³ gate. The aggregate job remains **failed** because its old duplicate-node negative fixture stopped in Python tree construction before querying geometry. The [exact raw job log](../evidence/mechanical-native-guide-055/development-checks/e681f55-placed/raw-job-log.txt) retains that failure.

The corrected fixture creates distinct Python wrappers around the same actual native children and verifies the intended duplicate topology before querying it. At source `b2c829beb5ae9a18c413d323fa08b8145766bbca`, [all three ownership methods passed in1.825s](../evidence/mechanical-native-guide-055/development-checks/b2c829b-owned/raw-job-log.txt), including critical join144, every malformed carrier/source-order negative and the exact-state three-radius proof. Current-source isolated14, world/placement/omission/bounds7, frozen-input and query3 jobs also passed. Its complete placed-component and covering suites remain pending at this notebook edition; focused successes do not replace those gates.

### Complete current-source prerequisite

At source `b2c829beb5ae9a18c413d323fa08b8145766bbca`, the full pinned native suite passed **349 tests in5415.320s**, with no failures or skips. The [full acquisition record](../evidence/mechanical-native-guide-055/development-checks/b2c829b-full/acquisition.json) verifies artifact15973018716, archiveSHA-256 `7a2dbe3b6dc0642d7f7db2308225d39f2ab7fdd373db322adaa6bccbf0a21d65`, all618archive entries and22retained runner outputs. The [exact raw job transcript](../evidence/mechanical-native-guide-055/development-checks/b2c829b-full/raw-job-log.txt) separately confirms neither registered project execution was requested. Its complete15-parent/465-post/603-eye/603-band,480full-material and164-wire/603-jacket records agree with the independent component run. The [current complete component job](../evidence/mechanical-native-guide-055/development-checks/b2c829b-placed/raw-job-log.txt) passed all six methods in1666.552s.

These are complete prerequisite fixtures, not055whole-assembly case outcomes. The operative Python CAD and test source remains at that reviewed revision. A separately reviewed scheduling-only workflow partitions the exact349methods, rejects incomplete/failed/skipped evidence, aggregates all shards before project execution and reserves a create-only repository ref for the registered stage/run. It does not change physical criteria or geometry. Study055remains unexecuted until its protocol is committed frozen and its exact execution marker is pushed.

## Failures and exclusions
The original054 result and its source remain unchanged. A passing local component does not establish whole-model fit, wired service, frame stiffness or physical retention. Preserve the original absolute-coordinate failure in its pinned source and raw record. Do not normalize locations or source dimensions to force a native identity check to pass.

## Interpretation
The failing guide is isolated. A uniform parent-frame implementation and strict full-input coverage guard have been implemented and are under native review. Study055 remains planned and unexecuted.

## Limitations
No complete055 assembly, six-case outcome, STEP reimport, manufacturing export, loaded-platform or physical acceptance exists. The final manifest/report/static/service/reimport gates remain required before Task5.

## Next steps
Test the exact shared production constructors for all posts, tacks and parent solids; review the coordinate/identity method; freeze the corrected source only after the native prerequisites pass. Then execute055 once and inspect all outputs and actual recorded-viewer controls.
