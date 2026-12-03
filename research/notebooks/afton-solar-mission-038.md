# Can the provisional rover sustain uphill progress over72h?

## Question
Can the provisional rover sustain uphill progress over72h?

## Hypothesis
Always-awake electronics exceed P126 harvest; initial storage and scheduled stops may permit route completion. Duty cycling reduces demand but does not qualify charging,parking,traction or reserve hardware.
Preregistered acceptance: absolute energy-ledger residual below1e-7Wh, storage within declared bounds, zero forced progress during stall/slip or disabled drive, persistent position and energy across nights/restarts. A failed hypothesis remains retained evidence.

## Inputs and assumptions
Read [source-linked input audit](../sources/afton72/input-audit.md), [power allocation](../../configs/afton72/power-budget.json) and [mission protocol](../../configs/afton72/mission.json). Units W,Wh,J,m,kg,s,rad,local ISOtimestamps. Deterministic model, no random seed. Every assumed range is exploratory, not a confidence interval or manufacturer guarantee. Official DNR route and DEM are reused without claiming wheel-scale contact. Battery5.55Wh is nominal nameplate calculation, not measured usable storage. OEM charging remains unqualified; enabled scenarios have an assumed charge cap and taper. Source photos remain local.

## Procedure
Planned in current clean checkout of lab remote031b1ceec12bfe233d0cd3fa88ba444e31540cd3. Freeze code/configuration/tests before execution; record actual runtime,source SHA,input and result hashes in each output manifest. Reproduce into a new empty output directory:

    python -m experiments.afton_solar_mission --output results/afton72-v2

## Observations and raw results
Not executed. Revision038 preserves the incomplete037 manifest-packaging attempt and adds exact per-step raw energy/phase records; no model result is overwritten. Preserve all model cases and state-transition events. Planned procedure is budget→force/energy coupling→persistent72h mission→numerical/independent review→actual browser capture→publication.

## Failures and exclusions
No new execution yet. Retain historical stage015 shutdown voltage failure,stage029 motion failures,and stage032 routewide reconstruction failure. No planned case exclusions.

## Interpretation
Simulation and allocation analysis only. No physical climbing,charging,GNSS availability or brake acceptance.

## Limitations
Motor/gearing,traction,Crr,pack sag,cell-voltage limits,temperature,holding and hardware shutdown remain uncalibrated. Clear sky is atmospheric input,not absence of trees or self-shading. Perfect GNSS and connectivity still incur allocated onboard electrical draw.

## Next steps
Execute frozen inputs,inspect raw failures and energy ledger,independent review,figures and actual screenshots. Publish source-pinned notebook with graph and system classifications while physical gates remain pending.
