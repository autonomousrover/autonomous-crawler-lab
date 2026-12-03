# Shared2S battery capacity and mass screening

## Question
How much useful nominal storage do complete lightweight packs add, and what uphill motor-energy penalty follows from replacing the existing battery allocation?

## Hypothesis
Preregistered before execution: extra complete pack energy can outweigh its approximate route energy penalty, while manufacturer evidence, charging compatibility, fit and measured traction remain separate selection gates. Use exact mass subtraction, energy conservation and limiting-case tests; do not interpret a numerical completion as a payload rating.

## Inputs and assumptions
The source-linked [manufacturer discovery](../sources/pi-wake-battery/input-audit.md), [six structured candidates](../../configs/pi-wake-battery/packs.json) and [retained source hashes](../sources/pi-wake-battery/sources.json) distinguish manufacturer values, calculated nominalWh and assumed ranges. No pack or rover was weighed. Baseline full CAD mass1.396260689kg includes an assumed600g glider and60g battery allocation (35–80g unknown range). New mass equals old total minus old allocation plus complete new pack and only incremental mounting/adapter mass; shared BMS/carrier remain counted once.

All usable energy is assumed80% nominal, with60/100% sensitivities. Approximate publisher masses use declared ranges;2200/5000 explicit±20g tolerances and product/collection1g conflicts remain. Old allocation, chassis−100/+200g, adapter ranges, rolling resistance0.04/0.08/0.16 and efficiency0.3/0.5/0.7 form exploratory bounds, not confidence intervals. Route is the official187.500098m profile,+33.928973m; wheel torque/gearing/traction are uncalibrated assumptions.

## Procedure
Run the dedicated command in [B manifest](../../results/battery-mass-screen/manifest.json). First integrate the optimistic `mgΔz+Crr*mg*horizontal_distance` bound; separately apply the retained torque-speed/current/traction model at each grade. Record input hashes, exact Python/numerical package versions and raw screen. The new namespace does not alter legacy subsystem inputs or overwrite old `run_all.py` outputs. Sensitivity bounds propagate declared input extremes rather than claiming a calibrated posterior.

## Observations and raw results
[Raw screening](../../results/battery-mass-screen/screen.json):

| Part | Nominal / assumed usableWh | New total kg | Added g | Route motorWh | Added motorWh |
| --- | --- | --- | --- | --- | --- |
| RER31100 | 5.55 / 4.44 | 1.396 | +0.00 | 1.5118 | +0.0000 |
| GEA8502S60E2 | 6.29 / 5.03 | 1.396 | +0.00 | 1.5118 | +0.0000 |
| GEA15002S40D | 11.10 / 8.88 | 1.411 | +15.00 | 1.5277 | +0.0159 |
| GEA222S60X76GT | 16.28 / 13.02 | 1.451 | +55.00 | 1.5718 | +0.0600 |
| GEA332S30X6GT | 24.42 / 19.54 | 1.516 | +120.00 | 1.6488 | +0.1370 |
| GEA50002S14NV | 37.00 / 29.60 | 1.562 | +165.66 | 1.7091 | +0.1974 |

The5000mAh endpoint adds165.66g and0.197393Wh (~13.1%) of modeled route motor energy over the1.511753Wh reference. Its assumed usable storage increases4.44→29.6Wh. This is a mass/energy screen, not proof the chassis can carry it. The850mAh55g pack plus5g assumed adapter replaces60g exactly. Sensitivity output gives each candidate's optimistic energy-bound range and separate drive status.

## Failures and exclusions
The attractive3000mAh transmitter pack is excluded from shared propulsion selection because the manufacturer gives no numerical discharge current; no invented rating is supplied. Existing Redcat750 retains unknown mass/dimensions/current and is a reference only. Every pack lacks a qualified sag/peak/connector/BMS/current path and complete installed solar charge profile. Advertised C×Ah current is arithmetic, not verified installed capability. The screen reports motor-only current separately from simultaneous Pi/controller/servo peak bus demand; nominal7.4V calculations do not resolve sag or converter limits.

## Interpretation
The numerical shortlist spans750/850/1500/2200/3300/5000mAh within2S7.4V. Bigger packs have a modest assumed rolling/gravity energy penalty on this route compared with added nominal storage; their bridge duration still depends on service and background loads. Capacity does not justify a larger charge current: C keeps the same hypothetical0.15A×8.4V cap,90% charge efficiency and taper, alongside the charge-inhibited control. Panel surplus, charger, qualified battery current and temperature/protection permission are separate limits.

## Limitations
**No candidate is qualified for unattended installed solar charging.** The Gens ace guide requires supervised charging outside the model and disconnection when full; simulations do not grant an exception. Pack-specific CC/CV/termination/temperature limits, cell-tap and connector details, internal protection/balancing, delivered usable energy, voltage sag, aging and peak current remain explicit nulls. Product/collection conflicts,5000URL “HV” text versus7.4V exact product specification and regional availability remain unresolved. Verify the delivered label/revision. Mechanical fit,CG,clearance,wheel torque,braking and contact physics were not redesigned or validated.

## Next steps
Use the common-service outcomes in041/042 to narrow a **bench** shortlist; obtain compatible manufacturer-approved charging/protection architecture before any installed use. Weigh complete delivered assemblies and baseline vehicle, measure usableWh/current/sag and actual drive force/parking on grade, then revisit CAD/fit/CG. Keep physical payload, charging and mobility acceptance pending.
