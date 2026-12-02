# Solar revision: evidence and remaining acceptance gates

## Question
What do the retained failure, routed repair, daily energy and full-contact motion results actually establish?

## Hypothesis
This is a chronological documentation decision after stages 023, 026, 028 and 029, not another numerical experiment or a retrospective preregistration.

## Inputs and assumptions
The [151-row inventory](../../configs/solar/revision-inventory.csv) distinguishes row-total allocations from manufacturer specifications. Battery/payload are counted once; the provisional 600 g glider is separate and is not an OEM measured mass. Native panel solids are retained; most electronics, connectors and antenna geometry are dimensional proxies. The [primary source bundle](../sources/solar-revision-2026-12-02/findings.md) records exact documents, hashes and the antenna-feed caveat.

## Procedure
Review the four original manifests, independent reviews, complete case inventories and actual captures. No simulation, physical build or charging was performed for this decision.

## Observations and raw results
The revised geometry is a modeled candidate for further engineering, not a build or charging release. Stage 023 retained six fit failures; stage 028 resolves the represented intersections with bounded passages and unchanged cable lengths. Stage 026 completes only 17 of 127 nominal daily schedules. Stage 029 has 111 passes and 309 failures, including zero passes in the 96 combined grade/obstacle cases. The higher and folded camera controls do not establish branch protection or a vehicle payload rating.

Read [retained CAD failures](solar-service-revision-023.md), [daily energy](solar-revised-energy-026.md), [routed repair](solar-routed-clearance-028.md) and [motion outcomes](solar-routed-dynamics-029.md).

## Failures and exclusions
All earlier failures remain. Stage 024 was never executed and stays superseded. Draft checkpoints 025 and 027 were never executed; this later decision replaces them without rewriting their chronology.

## Interpretation
The selected provisional architecture uses an upward-facing panel, a length-preserving PV service loop and explicit P105 extension, a 10.6 g GPS L1 stalk with internal short coax, and one centered camera with 100 mm, 50 mm and folded controls plus an empty rear mount. It remains an engineering model. The folded camera is parked; the virtual lens view is not calibrated imagery.

## Limitations
Actual chassis mass/geometry, traction, torque, mounts, thermal behavior, EMC, sealing, cable fatigue, optics, hinge release and branch impact remain unmeasured. GPS coverage is L1-only for the selected stalk. The SparkFun 33 ohm feed resistor gives about 2.21 V at the antenna’s typical 30 mA assumption; gain/current at that bias are unknown. Candidate charging, protection and compute-reserve circuits require qualified component limits and bench testing. No build, charging or physical vehicle acceptance is claimed.

## Next steps
Measure actual mass, CG, mount coordinates and component envelopes. Qualify antenna bias/gain, OEM battery charging/protection, reserve cold start, braking, cable/hinge strength and fatigue, seals and thermal/EMI behavior in new registered bench stages. Only then plan bounded physical route trials.
