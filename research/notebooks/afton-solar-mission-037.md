# Afton mission: retained incomplete packaging attempt

## Question
Can the initial72-hour mission run produce a reproducible evidence package?

## Hypothesis
The21-case mission should finish its numerical cases and emit a complete producing manifest.

## Inputs and assumptions
The [input audit](../sources/afton72/input-audit.md) accounts for the exact provisional inventory, every consumer, storage element, conversion stage and important unknown. Values are labeled manufacturer-specified, calculated or assumed; no newly measured hardware values are claimed. [Power allocation](../../configs/afton72/power-budget.json) includes exploratory ranges, and the [mission protocol](../../configs/afton72/mission.json) freezes all scenarios. The protocol's ranges are experimental choices, not confidence intervals.

Reuse sources: [official Afton terrain](../../results/afton/terrain/terrain_pipeline.json), [current full payload](../../results/solar-routed-clearance/revision-P126-camera100-upright/payload-for-physics.json), and the [kinematic replay](../../results/afton/mission.json). DNR chainage is187.500098m and net rise33.928973m. Five-metre grade windows are the reference; raw0.5m grade is a sensitivity. Terrain does not resolve roots, contact, soil friction or clearance. Nominal full mass1.396260689kg includes an assumed0.6kg glider; conservative CAD mass1.543039583kg and1.8kg total are sensitivities.

Battery7.4V×0.75Ah=5.55Wh is nominal nameplate energy; usable fractions0.6/0.8/1.0 remain assumptions. No measured pack voltage/SOC curve or sag model exists.20% stop and70% restart are energy policy thresholds. Enabled charging assumes0.15A×8.4V,90% efficiency and linear taper above80%SOC; OEM cell limits remain unknown. The control inhibits battery charging while allowing direct solar loads. Nominal20F reserve requires retained transient qualification at its actual voltage; aged12.6F retains stage015 failure. Reserve manager cold-start bias remains unresolved.

## Limitations
These are deterministic, uncalibrated models. No physical climbing, charging, brake, shutdown, payload, GNSS or network acceptance is claimed. Perfect positioning/connectivity are assumed while onboard receiver, antenna and Wi-Fi power remain in inclusive loads. No ML navigation is executed. Clear-sky atmosphere is distinct from an unshaded panel; forest and self-shading remain unknown. The20%uniform attenuation case is a small declared sensitivity, not a forest irradiance estimate. Ideal mechanical parking is an optimistic assumed anchor; actual static traction and braking require tests. Powered holding and no brake retain failure/rollback, but the2m rollback is a failure indicator, not a dynamic rollback prediction.

## Procedure
Source 86adbdb ran the 72-hour model ran after preregistration. The numerical results and all plot/CSV/JSON outputs completed, then relative output-path normalization raised a ValueError while writing the manifest. See the [exact failure record](../../results/afton72/execution-failure.txt) and explicitly [reconstructed provenance](../../results/afton72/recovery-manifest.json). The reconstructed manifest is not an original successful producing manifest. Python and dependency versions derive from the unchanged observed execution environment and its retained freeze; that recovery limit remains explicit.

    python -m experiments.afton_solar_mission --output results/afton72

## Observations and raw results
[All21numerical summaries](../../results/afton72/summary.json) and sparse display traces remain. No exact per-step ledger was exported. Numerical totals match revision038; the evidence package criterion failed.

![Retained numerical figure](../../results/afton72/mission.svg)

![Actual browser capture of incomplete package](../../results/afton72-captures/initial-failure.jpg)

## Failures and exclusions
Execution packaging failed after numerical completion. No outputs were overwritten and no scenario was excluded. A new node, [revision038](afton-solar-mission-038.md), fixes path normalization and adds exact per-step phase/energy records.

## Interpretation
This attempt is retained as failed packaging evidence. Use revision038 for the audited feasibility finding.

## Next steps
1. Qualify the actual battery, charger reset/defaults, protection and full shutdown reserve before charging-enabled hardware work. Measure usable energy, current, voltage sag, cell limits and dawn recovery.
2. Verify passive or mechanical slope holding, including loss of all electrical power. The assumed ideal anchor is a major feasibility condition.
3. Measure controller, compute/camera/Wi-Fi and transition currents. Test ESP-coordinated compute power switching; lowering awake time is more useful here than merely reducing payload mass.
4. Measure actual motor/gearing torque-speed-current, ESC/BEC/servo consumption, traction and rolling resistance on representative grades. Calibrate electrical and motion models together; retain stall/rollback controls.
5. Measure route panel orientation, irradiance and shading. A larger panel improves energy but adds mass and cannot cure traction or parking failure. Revisit storage only after loss and load measurements.
