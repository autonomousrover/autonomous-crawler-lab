# Afton route electrical demand and climbing limits

## Question
When can the full payload climb the official terrain, and what electrical demand follows?

## Hypothesis
A small ideal gravitational-work bound does not establish progress. Insufficient effective motor torque or traction must stop the route while retaining finite motor electrical demand.

## Inputs and assumptions
The [input audit](../sources/afton72/input-audit.md) accounts for the exact provisional inventory, every consumer, storage element, conversion stage and important unknown. Values are labeled manufacturer-specified, calculated or assumed; no newly measured hardware values are claimed. [Power allocation](../../configs/afton72/power-budget.json) includes exploratory ranges, and the [mission protocol](../../configs/afton72/mission.json) freezes all scenarios. The protocol's ranges are experimental choices, not confidence intervals.

Reuse sources: [official Afton terrain](../../results/afton/terrain/terrain_pipeline.json), [current full payload](../../results/solar-routed-clearance/revision-P126-camera100-upright/payload-for-physics.json), and the [kinematic replay](../../results/afton/mission.json). DNR chainage is187.500098m and net rise33.928973m. Five-metre grade windows are the reference; raw0.5m grade is a sensitivity. Terrain does not resolve roots, contact, soil friction or clearance. Nominal full mass1.396260689kg includes an assumed0.6kg glider; conservative CAD mass1.543039583kg and1.8kg total are sensitivities.

Battery7.4V×0.75Ah=5.55Wh is nominal nameplate energy; usable fractions0.6/0.8/1.0 remain assumptions. No measured pack voltage/SOC curve or sag model exists.20% stop and70% restart are energy policy thresholds. Enabled charging assumes0.15A×8.4V,90% efficiency and linear taper above80%SOC; OEM cell limits remain unknown. The control inhibits battery charging while allowing direct solar loads. Nominal20F reserve requires retained transient qualification at its actual voltage; aged12.6F retains stage015 failure. Reserve manager cold-start bias remains unresolved.

## Limitations
These are deterministic, uncalibrated models. No physical climbing, charging, brake, shutdown, payload, GNSS or network acceptance is claimed. Perfect positioning/connectivity are assumed while onboard receiver, antenna and Wi-Fi power remain in inclusive loads. No ML navigation is executed. Clear-sky atmosphere is distinct from an unshaded panel; forest and self-shading remain unknown. The20%uniform attenuation case is a small declared sensitivity, not a forest irradiance estimate. Ideal mechanical parking is an optimistic assumed anchor; actual static traction and braking require tests. Powered holding and no brake retain failure/rollback, but the2m rollback is a failure indicator, not a dynamic rollback prediction.

## Procedure
The [producing manifest](../../results/afton-route-energy/manifest.json) pins source and inputs. Python3.15.2 and Matplotlib3.11.2 produced108cases: two CAD mass profiles ×three friction coefficients ×three rolling coefficients ×three effective wheel stall torques ×raw/smoothed grade. Unit tests cover work conservation, slope/speed units, stall and slip. Run:

    python -m experiments.afton_route_study --output results/afton-route-energy

## Observations and raw results
All108cases are retained;15complete and93fail. [Raw curves](../../results/afton-route-energy/curves.json) retain unreachable later samples as diagnostics, not actual progress; the first failure latches the route. A failed attempt draws finite current for5s. No case was dropped.

Nominal mass gives464.736J gravitational work and205.460J rolling work atCrr0.08. The50%efficiency optimistic motor bound is0.372331Wh. The separate effective DC model consumes1.511753Wh of motor-bus energy for the full nominal route, before electronics and steering. Default route motor demand ranges2.884–5.815W. Torque and current parameters are assumptions, not a specified motor/gearing calibration.

![Force-limited route results](../../results/afton-route-energy/route-energy.svg)

![Actual browser capture](../../results/afton72-captures/climbing-full.jpg)

## Failures and exclusions
93failed climbing cases remain. Existing stage029 has111/420modeled passes and zero passes in96combined grade/obstacle cases. This new quasi-static model does not remove those contact/obstacle limitations. No ML, contact dynamics, steering/path control or routewide photogrammetry is inferred.

## Interpretation
Motor energy exceeds the ideal work bound, while electronics dominate long stationary periods. More solar energy cannot make a torque- or traction-limited rover climb. The declared drive model can actually fail to progress; it is distinct from prescribed kinematic replay.

## Next steps
1. Qualify the actual battery, charger reset/defaults, protection and full shutdown reserve before charging-enabled hardware work. Measure usable energy, current, voltage sag, cell limits and dawn recovery.
2. Verify passive or mechanical slope holding, including loss of all electrical power. The assumed ideal anchor is a major feasibility condition.
3. Measure controller, compute/camera/Wi-Fi and transition currents. Test ESP-coordinated compute power switching; lowering awake time is more useful here than merely reducing payload mass.
4. Measure actual motor/gearing torque-speed-current, ESC/BEC/servo consumption, traction and rolling resistance on representative grades. Calibrate electrical and motion models together; retain stall/rollback controls.
5. Measure route panel orientation, irradiance and shading. A larger panel improves energy but adds mass and cannot cure traction or parking failure. Revisit storage only after loss and load measurements.
