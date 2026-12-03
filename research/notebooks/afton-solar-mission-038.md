# Afton 72-hour solar mission feasibility

## Question
Can the provisional design make sustained uphill progress, and what prevents continuous operation?

## Hypothesis
Always-requested awake computing exceeds P126 harvest. Initial storage and stops may permit single-route completion, while charge authority, parking, motor limits and reserve qualification govern feasibility.

## Inputs and assumptions
The [input audit](../sources/afton72/input-audit.md) accounts for the exact provisional inventory, every consumer, storage element, conversion stage and important unknown. Values are labeled manufacturer-specified, calculated or assumed; no newly measured hardware values are claimed. [Power allocation](../../configs/afton72/power-budget.json) includes exploratory ranges, and the [mission protocol](../../configs/afton72/mission.json) freezes all scenarios. The protocol's ranges are experimental choices, not confidence intervals.

Reuse sources: [official Afton terrain](../../results/afton/terrain/terrain_pipeline.json), [current full payload](../../results/solar-routed-clearance/revision-P126-camera100-upright/payload-for-physics.json), and the [kinematic replay](../../results/afton/mission.json). DNR chainage is187.500098m and net rise33.928973m. Five-metre grade windows are the reference; raw0.5m grade is a sensitivity. Terrain does not resolve roots, contact, soil friction or clearance. Nominal full mass1.396260689kg includes an assumed0.6kg glider; conservative CAD mass1.543039583kg and1.8kg total are sensitivities.

Battery7.4V×0.75Ah=5.55Wh is nominal nameplate energy; usable fractions0.6/0.8/1.0 remain assumptions. No measured pack voltage/SOC curve or sag model exists.20% stop and70% restart are energy policy thresholds. Enabled charging assumes0.15A×8.4V,90% efficiency and linear taper above80%SOC; OEM cell limits remain unknown. The control inhibits battery charging while allowing direct solar loads. Nominal20F reserve requires retained transient qualification at its actual voltage; aged12.6F retains stage015 failure. Reserve manager cold-start bias remains unresolved.

## Limitations
These are deterministic, uncalibrated models. No physical climbing, charging, brake, shutdown, payload, GNSS or network acceptance is claimed. Perfect positioning/connectivity are assumed while onboard receiver, antenna and Wi-Fi power remain in inclusive loads. No ML navigation is executed. Clear-sky atmosphere is distinct from an unshaded panel; forest and self-shading remain unknown. The20%uniform attenuation case is a small declared sensitivity, not a forest irradiance estimate. Ideal mechanical parking is an optimistic assumed anchor; actual static traction and braking require tests. Powered holding and no brake retain failure/rollback, but the2m rollback is a failure indicator, not a dynamic rollback prediction.

## Procedure
The [producing manifest](../../results/afton72-v2/manifest.json) pins source6ce9839, seven inputs and67outputs. The [supplemental import inventory](../../results/afton72-v2/reproduction-inputs.json) pins the reused reserve transient model and environment lock. Python3.15.2; pvlib0.16.1; NumPy2.5.5; pandas3.1.2; SciPy1.18.1; Matplotlib3.11.2; h5py3.16.0. Install the [frozen environment](../../configs/afton72/requirements-lock.txt). Run in the lab root, into an empty directory:

    python -m experiments.afton_solar_mission --output results/afton72-v2

The72-hour interval is September 7, 2022at 00:00 CDT through September 10at 00:00 CDT, America/Chicago. pvlib Ineichen clear-sky input uses44.8417N,92.7707W,218m altitude, solar position, climatological Linke turbidity and isotropic plane-of-array transposition. Panel attitude uses the nearest replay body-up normal;0.92thermal factor and0.85PV-to-bus conversion are assumed. No lamination loss is applied again to expectedSTC power. The [one-minute solar reference](../../results/afton72-v2/solar-reference.csv) is retained. Efficient1s driving and30s parked steps split at route/control/energy boundaries; a0.5s/15s comparison tests sensitivity. No fine-step vehicle contact simulation runs through parked nights.

## Observations and raw results
Independent audit verifies221,707exact integration rows across21cases;15complete the single route. The [review](../evidence/afton72-final-audit.md) reconciles all input/output hashes, storage bounds, phase timing and transitions. Maximum cumulative energy residual is4.02e-12Wh.

| Scenario | Distance m | Rise m | PV bus Wh | Delivered load Wh | Shutdowns/restarts | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| always_unshaded | 187.50 | 33.93 | 29.38 | 25.99 | 7/6 | Single route complete |
| duty_unshaded | 187.50 | 33.93 | 29.80 | 29.52 | 5/4 | Single route complete |
| always_shade20 | 187.50 | 33.93 | 23.49 | 22.03 | 6/5 | Single route complete |
| duty_shade20 | 187.50 | 33.93 | 23.84 | 24.18 | 5/4 | Single route complete |
| always_no_charge | 155.94 | 27.71 | 29.85 | 5.94 | 1/0 | Energy stop |
| low_torque | 1.50 | 0.13 | 29.89 | 28.66 | 8/7 | Torque/traction failed |
| low_traction | 0.00 | 0.00 | 29.74 | 28.59 | 8/7 | Torque/traction failed |
| active_hold | 153.94 | 27.44 | 29.91 | 34.01 | 1/0 | Parking failed |
| no_brake | 153.94 | 27.44 | 29.91 | 6.87 | 1/0 | Parking failed |
| aged_reserve | 0.00 | 0.00 | 29.74 | 3.81 | 0/0 | Reserve inhibited |
| P105 | 187.50 | 33.93 | 66.14 | 43.28 | 10/9 | Single route complete |

The always-requested awake reference stops at155.94m after17min51s, retains position overnight under the ideal parking assumption, restarts after recharge at 11:52:56 CDT, and completes the187.50m route at 11:56:57on September 7. It has7shutdowns and6restarts over72h. Pi power is achieved for3.498h, not72h. Its remaining mission is parked. Total PV harvest29.383Wh is far below425Wh needed for uninterrupted parked electronics alone.

Duty cycling completes at 07:04:27on September 7. Controller awake time is19.636h; Pi powered time is2.936h. Its higher total delivered energy29.518Wh reflects more controller availability and different scheduling, not a higher instantaneous compute load or more Pi uptime. Do not compare delivered totals as identical work schedules. Both cases depend on an assumed charge profile and ideal parking.

The no-charge control has no battery charging, stops at155.94m and never restarts. Active2W holding exhausts power and records rollback; no brake records rollback at the first stop. These are failed-position-retention results even though sunlight arrives later. Low torque stops near1.5m; low traction at0m. Aged12.6F reserve is inhibited at admission by the retained voltage transient guard. Extra panel output(P105) improves harvest and controller availability but still fails to support uninterrupted awake computing.

Halving time steps preserves route completion, distance and7/6events; PV differs by0.000097Wh and delivered load by0.01823Wh(0.0702%). Event times can shift by parked-step resolution. Sparse display curves are nearest samples, not integration data. Every case retains an exact gzipped per-step CSV with phase,dt,served energy,charge,loss,spill and unserved energy; use those for integration. Subsystem energy totals close at bus-load plus actual cap-output boundary.

![72-hour results](../../results/afton72-v2/mission.svg)

![Actual browser replay capture](../../results/afton72-captures/mission-plots.jpg)

## Failures and exclusions
All21cases retained. Six do not complete: charging inhibited, low torque, low traction, active holding, no brake and aged reserve. Prior failed package037 remains separate. No scenario is declared hardware accepted. Preflight review failures and regression corrections are recorded in the [preflight log](../evidence/afton72-preflight-review.md). The underlying pvlib/pandas dayofyear deprecation warning is retained as a software compatibility note; it did not change numerical validation.

## Interpretation
The model supports conditional completion of this single uphill route through a72-hour mission. It does not support continuous awake operation or physical vehicle acceptance. The principal energy limitation is electronics uptime; key feasibility conditions are validated charging, reliable unpowered parking, a qualified reserve and sufficient actual traction/torque. Payload reduction changes gravitational work but cannot resolve these conditions alone. The0.372Wh ideal motor bound is optimistic; the bounded motor model uses1.512Wh for the climb and may fail entirely under weaker parameters.

## Next steps
1. Qualify the actual battery, charger reset/defaults, protection and full shutdown reserve before charging-enabled hardware work. Measure usable energy, current, voltage sag, cell limits and dawn recovery.
2. Verify passive or mechanical slope holding, including loss of all electrical power. The assumed ideal anchor is a major feasibility condition.
3. Measure controller, compute/camera/Wi-Fi and transition currents. Test ESP-coordinated compute power switching; lowering awake time is more useful here than merely reducing payload mass.
4. Measure actual motor/gearing torque-speed-current, ESC/BEC/servo consumption, traction and rolling resistance on representative grades. Calibrate electrical and motion models together; retain stall/rollback controls.
5. Measure route panel orientation, irradiance and shading. A larger panel improves energy but adds mass and cannot cure traction or parking failure. Revisit storage only after loss and load measurements.
