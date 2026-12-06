# 056 native Common and STEP diagnosis

Read-only analysis of registered production `ec3613b07d71b56f0af1f5e352ff44840919b4ca`, workflow 47637684369 and job 146055759399, using packet commit `3c6a9e56c2b2158010849db401d04a96ad3782e5`. The frozen placement is `639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0`. No native queries were executed in this diagnosis. Task 4 remains open and Task 5 remains gated.

## Common

I joined the checkpoint pair rows to `design.json` instances and the tack’s recorded owner at `routing.retention.trees[retainer].anchor`. Counts include both successful and failed candidate queries. Native and STEP error intersection compares unordered pairs of (label, solid index).

| Pair family | Nominal errors / candidates | STEP errors / candidates |
| --- | ---: | ---: |
| Tack and its own jacket | 139 / 664 | 109 / 664 |
| Tack and its own printed guide parent | 106 / 603 | 50 / 603 |
| Tack and other jackets | 0 / 3,089 | 0 / 3,089 |
| Tack and other printed bodies | 0 / 1,249 | 0 / 1,249 |
| All candidates | 245 / 36,766 | 159 / 36,762 |

There are 72 pairs with errors in both results, 173 only before export and 87 only after import. All 404 errors carry `Invalid OCCT common result`. All installed nominal and mapped STEP solids passed the pair audit’s operand validity and volume screen. No *successful* tack pair query exceeds 1e-6 mm³. Each of the 139 native and 109 STEP own-jacket errors uses a single-sector tack. All 58 own-jacket candidate queries involving a two-sector tack succeed in both. Each printed-parent error population has one two-sector example. This rules out tack fusion at a section join as a necessary cause.

`mechanical_r2_system_cad.py:72–121` computes Common before volume/contacts and logs exceptions as failures. `mechanical_r2_boolean.py:11–37` configures non-destructive serial OCCT and rejects an invalid result before volume evaluation. Thus the reported error specifically means result validity failed after Build returned a shape. The journal contains no BRepCheck subshape status, raw result topology, or per-pair applied clip path. A heavily featured printed parent can first be clipped to a padded window. `system_cad.py:178–183` falls back to the original parent if the auxiliary clip is invalid or empty. Tack/jacket failures do not involve those printed-parent windows.

The leading hypothesis is sensitivity of Common at intended coincident curved material boundaries. `mechanical_r2_routing_support.py:581–614` derives tack boundaries from the jacket OD and source interval. Every failed pair is tied to that tack’s material interface. STEP changes the failing pair population while larger, independently detected overlaps remain stable. The evidence leaves open whether section placement, seam/p-curve representation, local guide cut/fusion, or the optional parent clip is the proximate trigger.

The three genuine collisions persist before and after STEP, with effectively identical volumes outside allowances. `PCB8/PCB8-tray[0] × dock/PCB8-post0-screw[0]` is 0.0119181071 mm³, `exterior/pv-plug-fork[0] × exterior/fork-1-screw[0]` is 0.2260068354 mm³, and `frame/deck-0[0] × PCB10/PCB10-tray[0]` is 6.64889 mm³. Each requires its own geometric review. Materials, local retention and exterior also fail independently in the selected case.

## STEP

The committed `assembly.step.gz` contains 4,617 MANIFOLD_SOLID_BREP declarations, exactly the nominal flattened solid count. Import is reported valid and the matcher consumed 4,616 solids, leaving one missing original and one extra valid imported solid. The unmatched imported solid measures 1,979.691760318 mm³, COM [102.459751796, 59.918973816, 218.541674898] mm and bounds [[86.951810577, 44.916095103, 215.896577341], [116.957615494, 74.921900020, 220.909879248]] mm. Its minimum Z agrees with the original aggregate panel minimum Z to approximately 4.5e-13 mm. The retained source order [0–25, 32, 33] and `junction_index: 32` suggest the missing slot `exterior/panel[26]` is the supplier junction. Source-derived child identity still needs verification because `solids()` traversal is not an identity contract.

`solar_revision.py:146–178` verifies the source hash, enumerates source solids, moves the retained set and forms the panel compound. `mechanical_r2_system_cad.py:664–668,845–855` writes the assembly and reimports before final verdict. `system_cad.py:131–158` flattens each original labeled shape, uses `loaded.solids()` for the imported side and consumes candidates greedily through strict COM, bounds and volume checks. Aggregate native panel properties give no per-solid pre-export residuals. Equal serialized and imported counts strongly disfavor a simple lost export or simple dedup-only explanation. They cannot establish one-to-one physical identity or distinguish property drift from an ambiguous match. The supplier text has 34 solid definitions and the roof-only delivered STEP has 107. These are text-level counts, not proofs of XCAF occurrence multiplicity or native identity.

## Focused successor probes

1. Replay the exact source-derived persistent `harness/cut-118[3] × tack/cut-118-2[0]` and `frame/deck-2[0] × tack/cut-156-0[0]` in the pinned producer environment. Include the two-sector printed example `J1524/J1524-tray[0] × tack/cut-023-2[0]`, one neighboring successful own-interface pair, and existing disjoint/contact/penetration assertions around 1e-6 mm³. Start with the installed operands in the producer’s global frame. Record BRepCheck statuses per subshape, computed result dimensionality, child IDs, analytic surfaces and seams, locations, orientations, raw tolerances and volume bounds. Verify operand state before and after. Compare the exact fused parent alone against its exact padded window, then compare original versus round-tripped operands one at a time. For the jacket, test a pair-local frame as a separately verified representation change. Use an original-only and STEP-only pair if the persistent examples do not reproduce the changed population.
2. Extract the supplier junction by the actual retained child occurrence with cumulative orientation and Location. Tabulate source, posed original and imported per-child properties and identity for junction-only, full panel, and the already committed roof/assembly STEP as separately authorized. Compare direct TopoDS child occurrences, deduplicated traversal and XCAF product/occurrence ancestry, including `IsSame` and `IsPartner`. Build the 28-by-28 candidate-edge graph with the current gates (COM <1e-4 mm, each bounding corner <0.002 mm and current volume abs/rel tolerances). Check whether a complete one-to-one assignment exists before changing the matcher. If a perfect matching exists, regress greedy-order failure with preserved multiplicity. If the junction has no feasible edge, inspect individual residuals and compare raw-versus-posed-versus-written-versus-reloaded geometry to isolate source representation, placement, writer or reader. Add synthetic shared-shape and distinct-but-identical-shape occurrence negatives to keep duplication or omission visible.
3. Implement only the correction supported by reproducible evidence. Preserve the underlying geometry, baseline source/child membership and all labels. An exact alternative query must still demonstrate a valid native result with finite bounded overlap at the 1e-6 mm³ pair threshold and resolve real penetrations. Guide and jacket witnesses retain 1e-7 mm³ thresholds. STEP acceptance still requires complete one-to-one matched solids, none missing or extra, and the strict independent post-import pair audit. Neither a query exception nor a near-zero integral from an invalid result qualifies as zero overlap.

## Checkpoint timing

Elapsed values come from all seven committed journal segments. First and last error times are seconds since run start. Pair counts refer to logged pair events.

| Phase | Start, s | Elapsed, s | Pairs | Errors | First / last error, s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native shape build | 0.41 | 1340.01 | 0 | 0 | |
| Routing build within native build | 6.99 | 1321.41 | 0 | 0 | |
| Routing helper | 1376.84 | 1302.92 | 11646 | 0 | |
| Selected nominal pairs | 3032.61 | 1426.77 | 36766 | 245 | 3056.28 / 4451.23 |
| Wired service | 4646.58 | 867.81 | 4145 | 0 | |
| Old box control | 5514.39 | 45.83 | 1318 | 0 | |
| Commercial comparator | 5560.23 | 47.00 | 1252 | 0 | |
| Larger pack control | 5607.22 | 31.26 | 29 | 0 | |
| Assembly STEP write | 5777.78 | 15.61 | 0 | 0 | |
| STEP read, match and pairs | 5793.39 | 1689.02 | 36762 | 159 | 5965.65 / 7456.95 |

Evidence is in [producer checkpoints](https://github.com/pwdel/autonomous-crawler-lab/tree/3c6a9e56c2b2158010849db401d04a96ad3782e5/research/evidence/mechanical-checkpointed-system-056/producer-environment/056-run-01-checkpoints), the [frozen placement identity](https://github.com/pwdel/autonomous-crawler-lab/blob/3c6a9e56c2b2158010849db401d04a96ad3782e5/research/evidence/mechanical-checkpointed-system-056/descriptor-identity.json), and [run results](https://github.com/pwdel/autonomous-crawler-lab/tree/3c6a9e56c2b2158010849db401d04a96ad3782e5/results/mechanical-r2/056-run-01).
