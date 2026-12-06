# Native wire-guide construction and retained assembly

## Question
Can every source-defined guide be constructed validly in its installed frame and support the six complete assembly and service screens?

## Hypothesis
Constructing each parent and its retained features in one parent-relative coordinate frame, then applying a checked rigid placement, should preserve the declared geometry while avoiding the coordinate-sensitive native cut observed in054. This remains a hypothesis until the shared production operations pass individual native tests and a separate frozen whole-assembly run. Do not add a special case for one guide or relax any validity, wall, retention, collision, service or export requirement.

## Inputs and assumptions
Retain the approved one GEA352S60X6GT 3500 mAh 2S pack, the 310 × 210 × 210 mm nominal enclosure and original roof/mast/antenna/chassis intent. Keep JP201 open and charging disabled. The preserved [054 descriptor](../../configs/mechanical-r2/system-placement-054-freeze.json) hashes to `6e1419fb3e0bb34b2d8a3c7a703d709a50bf95b133871d3e1ea8d09c756836d3`. No corrected055 descriptor or whole-project result exists yet. All earlier material, joint, preforming, frame-motion and donor assumptions remain conditional.

## Procedure
First diagnose standalone source-defined guides in original order with shared and fresh cutters, and in installed versus parent-relative coordinates. Record guide identity, source fields, shape validity, volume/bounds and operand bytes. Separate byte/flag changes from demonstrated geometry or tolerance changes. Extend individual coverage to every operative post, resin band and fused parent. Validate rigid placement, inverse placement, unchanged source dimensions and final world geometry. These are component fixtures, not a whole assembly or project solve.

After correction, obtain independent source/method review and full native fixture evidence. Then freeze all committed055 inputs, exact tools and the same six cases before one explicit execution. The requested output will be a fresh `results/mechanical-r2/055-run-01`. Preserve any failed or interrupted execution and use a new ID for a changed executed revision.

## Observations and raw results
The [054 attempt](../../results/mechanical-r2/054-run-01/manifest.json) passed independent descriptor coverage but stopped in native guide construction. No complete assembly or case result was produced.

The [isolated diagnostic](../evidence/mechanical-native-guide-055/development-checks/1782375-world/acquisition.json) at source `1782375e92636da3d40ff55a2ac5563681be5b16` constructed465 individual guide posts in145.5947708 seconds using1,449 cached tools. Only `retainer/158`, anchored to `J1515/J1515-tray`, failed. Its15-cutter Boolean repeated the failure with fresh world-coordinate tools. Each cutter separately and prefixes1–14 were valid; the full cut produced three invalid pieces. This excludes shared-cache reuse as a necessary cause for that failure.

Using the same source geometry relative to the parent origin `[115,83,79]` mm produced one valid200.07993619610653 mm³ solid, also valid after placement back into world coordinates. The fresh-parent operand byte check stayed unchanged; the world check did not. This establishes a numerical-coordinate dependence for the isolated operation, not a physical dimensional correction or proof that all production operations now succeed.

## Failures and exclusions
The original054 result and its source remain unchanged. A passing local component does not establish whole-model fit, wired service, frame stiffness or physical retention. Preserve the original absolute-coordinate failure in its pinned source and raw record. Do not normalize locations or source dimensions to force a native identity check to pass.

## Interpretation
The failing guide is isolated. A uniform parent-frame implementation is being prepared for review. Study055 remains planned and unexecuted.

## Limitations
No complete055 assembly, six-case outcome, STEP reimport, manufacturing export, loaded-platform or physical acceptance exists. The final manifest/report/static/service/reimport gates remain required before Task5.

## Next steps
Test the exact shared production constructors for all posts, tacks and parent solids; review the coordinate/identity method; freeze the corrected source only after the native prerequisites pass. Then execute055 once and inspect all outputs and actual recorded-viewer controls.
