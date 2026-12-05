# Full-rover interconnect sourcing and low-quantity economics

## Question
Does a custom junction PCB reduce cost, weight or lead time compared with a serviceable harness for the complete latest solar rover, in orders for one and five rovers?

## Hypothesis
Preregistered before final procurement analysis: a promotional bare PCB may cost less than several connector sets, but the assembled carrier will retain external mating hardware. Its material advantage is therefore conditional on connection count, tooling already owned, assembly labor and delivery. Reject an unconditional “PCB is cheaper/faster” conclusion. Compare equal functional scope and report both alternatives even if neither dominates.

Acceptance: independently cover all25 assemblies and89 named interfaces; count one shared battery, eight reserve cells, both halves/contacts of every mating connection, native CSI/RF cables, support electronics, boards, wires and mounting. Produce complete reference-level installed BOMs and combined purchase orders for1/5 units. Include quantity rounding, minimum displayed versus verified minimum distinctions, price-break overbuy, spares, and separately purchased tools. Unknown cost/mass is never silently zero. Every numeric input has a source class and a range or an explicit published point-value caveat. Prices are USD observations, not checkout promises.

## Inputs and assumptions
Approved scope: [design](../../docs/superpowers/specs/2026-12-04-rover-interconnect-design.md). Independent requirements and sourcing records are under configs/interconnect and research/sources/interconnect-2026-12-04. Manufacturer masses are specifications; CAD mass uses geometry and density assumptions; electronics/wire/assembly estimates are design assumptions until measured. Full vendor page caches remain local; published facts are paraphrases, citations and SHA256 pointers. Conflicting indexed observations remain visible. Lead time separates fabrication, assembly, shipping and stocked distribution; unquoted delivered charges remain unquoted.

## Procedure
Freeze and commit requirements, final canonical model, sourced market records, runner and tests before the final analysis. Run python -m experiments.interconnect_study --stage sourcing --output ABSENT_DIRECTORY. The manifest records the exact executable, versions, command, source commit and input/output hashes. Compare harness, carrier and large-junction screening on equivalent functionality. Native PCB dimensions from stage046 replace illustrative board sizes. Screen EAGLE/KiCad/Fritzing licensing and actual software used separately from public latest-version observations. Inspect the complete result figure, review controls and actual browser screenshot before publication.

## Observations and raw results
Final run pending. Initial connector examples and native component sources are retained as discovery inputs, rather than a full-rover cost result. Canonical engine regression tests detect omitted assemblies/ports, open conductor paths, wrong CSI/RF media and duplicate module accounting. Test passes describe those declarations only.

## Failures and exclusions
Retain obsolete/zero-stock connector controls, conflicting prices and unverified ordering minima. No hardware is ordered. Assembly, tax, shipping, tariff, pack qualification and actual energized operation are not inferred from a bare-board promotion.

## Interpretation
No final cost or weight winner claimed before the complete BOM and actual layout are evaluated. A negative PCB result is a valid outcome.

## Limitations
No chassis load test, manufacturer stock reservation, landed-cost quote or measured part weighing. Estimated component masses and assembly charges can dominate a small claimed difference; report sensitivity instead of false precision.

## Next steps
Complete native electrical closure044, bounded breadboard/rail tests045 and actual carrier046; publish the equivalent-scope comparison with remaining hardware gates. Combined system acceptance belongs only in the documentation hierarchy.
