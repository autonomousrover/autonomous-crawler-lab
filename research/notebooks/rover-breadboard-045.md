# Native solar-rover breadboard and bounded electrical tests

## Question
Can the complete candidate be represented as a realizable native breadboard/fixture layout with the same required connections, and which source-loss, rail, reserve, isolation and stop conditions meet the declared model bounds?

## Hypothesis
Preregistered before stage 045 execution. A native wiring model can preserve the 25-assembly, 89-interface candidate while keeping motor, pack, solar-charge and reserve currents off solderless contacts. A shared ground label alone is insufficient: use explicit source/return routes and inspect actual native buses, rail breaks and pin mappings. Component adapters and offboard assemblies remain identifiable and separately accounted.

The optimistic capacitor calculation predicts a nominal five-second 6 W task can fit in a healthy 20 F bank at the stated 4.86 V admission and 4.025 V cutoff with 75% assumed conversion, before additional losses. The aged 12.6 F case stores 46.74 J between those nominal thresholds and provides 35.05 J at the assumed 75% conversion efficiency, before ESR and standby losses. It therefore has 5.05 J of modeled margin over 30 J at nominal conditions; the adverse ready/cutoff corner provides about 20.2 J and does not cover 30 J. The 9.9405 s full-timeout demand of 59.64 J exceeds the aged optimistic 35.05 J delivered under that efficiency assumption. Added series loss can only reduce available delivery. Predict at least these failures, rather than requiring every scenario to succeed. Test the actual accepted values at the producer snapshot, not rounded text labels.

Acceptance: genuine loadable Fritzing project and exported view; independent required conductor/net and physical bus equivalence; numbered holes/rails/jumper schedule; no omitted assembly or fictitious native link. Actual ngspice batch decks/logs/traces for stated analog bounds, with independent unit/limiting/conservation checks. Report energy residual tolerance and numerical-step sensitivity before declaring conservation. Logic checks must follow the specified circuit and GPIO events, distinguish clean completion/forced timeout/UVLO and preserve actuator rearm independence. No simulated output establishes real pack charging, motor behavior, loop stability, firmware timing or physical safety.

## Inputs and assumptions
Consume the independently reviewed stage 044 canonical model, requirements, construction, protocol, stock/source records and final native netlist. The producing commit/input SHA256 manifest selects the actual revision. Main pack GEA222S60X76GT remains a mass/connector bench candidate; its guide excludes unattended installed solar charging, so JP201 remains physically open. Source, parasitic, capacitance/ESR, efficiency, current, timing, temperature and device leakage assumptions are explicit. Purchased-module internal paths follow manufacturer documentation; unsupported internal behavior is an exclusion, never an invented device simulation. Low-current breadboard fixtures/adapters do not enter installed rover mass. New stop-sense loss includes the complete circuit and distinguishes incremental consumption from the older baseline.

## Procedure
Commit source, native input, scenario protocol and tests before the first full execution. Use actual installed Fritzing 1.0.1-1+b4 and ngspice 47, recording full executable/version output and source/input/output hashes. Public latest-release listings are not execution versions. Fritzing source GPLv3 and part graphics CC BY-SA 3.0 require attribution for reused graphics. Native export exit status alone is insufficient; verify loaded part IDs, physical buses, ports and visible wiring.

Run nominal/low-input/tolerance rail cases, bounded inrush, power-off/service injections, stop/reset, main removal/recovery, fresh/stale completion and request edges, held/unheld supply, new/aged reserve and full timeout. Include the discarded BQ33100 startup limitation as a manufacturer-limit control with its actual scope. Test ESP absent with main healthy separately from main lost; disclose any unbounded normal-session behavior rather than adding an ideal watchdog not in the drawing. Resolve any GPIO40 differences from the earlier host 039 contract explicitly. Preserve every failed/unsupported case with raw data, reason and bounds. Use standard scientific plots with units and thresholds, plus a separate actual browser/application screenshot of the produced layout/results.

## Observations and raw results
Not executed. Stage 044 supplies a candidate and analytic failure predictions; it does not supply stage 045 waveforms or a physical breadboard.

## Failures and exclusions
No hardware ordered, assembled or energized. No complete ESP/Pi firmware, GNSS/RF reception, motor thermal/traction or undocumented power-converter loop model is implied. Unknown OEM pinouts, full shutdown latency and practical cell behavior remain physical qualification gates. Record native-loader errors and model limitations explicitly rather than replacing the requested native project with an SVG drawing.

## Interpretation
Pending actual native and numerical execution. A failed energy or isolation case can complete the experiment and informs the redesign; it cannot pass a hardware acceptance gate.

## Limitations
Model-supported margins depend on unmeasured loads, source conditions, parasitics, device limits and package/cable assumptions. Measured geometry, actual loop currents, component/connector heating, retained OS behavior and environmental conditions are outside this desktop study. Only the stated model is being tested.

## Next steps
Use the resulting wiring/electrical bounds to constrain carrier 046 and the equivalent-scope BOM comparison. Prioritize measurements of complete-board idle/task energy, shutdown duration, source isolation, supported storage/charging and real motor/stop capability before autonomous operation. Root integrates visual evidence, hierarchy and searchable publication after independent review.
