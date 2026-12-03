# Afton rover state power and storage budget

## Question
Which recovered and assumed operating loads bound the provisional rover?

## Hypothesis
Inclusive controller and compute allocations can cover all consumers without counting GNSS, camera or radios twice. Test rail conversion once, separate motor demand and retain unknown usable storage and charging limits.

## Inputs and assumptions
The [input audit](../sources/afton72/input-audit.md) accounts for the exact provisional inventory, every consumer, storage element, conversion stage and important unknown. Values are labeled manufacturer-specified, calculated or assumed; no newly measured hardware values are claimed. [Power allocation](../../configs/afton72/power-budget.json) includes exploratory ranges, and the [mission protocol](../../configs/afton72/mission.json) freezes all scenarios. The protocol's ranges are experimental choices, not confidence intervals.

Reuse sources: [official Afton terrain](../../results/afton/terrain/terrain_pipeline.json), [current full payload](../../results/solar-routed-clearance/revision-P126-camera100-upright/payload-for-physics.json), and the [kinematic replay](../../results/afton/mission.json). DNR chainage is187.500098m and net rise33.928973m. Five-metre grade windows are the reference; raw0.5m grade is a sensitivity. Terrain does not resolve roots, contact, soil friction or clearance. Nominal full mass1.396260689kg includes an assumed0.6kg glider; conservative CAD mass1.543039583kg and1.8kg total are sensitivities.

Battery7.4V×0.75Ah=5.55Wh is nominal nameplate energy; usable fractions0.6/0.8/1.0 remain assumptions. No measured pack voltage/SOC curve or sag model exists.20% stop and70% restart are energy policy thresholds. Enabled charging assumes0.15A×8.4V,90% efficiency and linear taper above80%SOC; OEM cell limits remain unknown. The control inhibits battery charging while allowing direct solar loads. Nominal20F reserve requires retained transient qualification at its actual voltage; aged12.6F retains stage015 failure. Reserve manager cold-start bias remains unresolved.

## Limitations
These are deterministic, uncalibrated models. No physical climbing, charging, brake, shutdown, payload, GNSS or network acceptance is claimed. Perfect positioning/connectivity are assumed while onboard receiver, antenna and Wi-Fi power remain in inclusive loads. No ML navigation is executed. Clear-sky atmosphere is distinct from an unshaded panel; forest and self-shading remain unknown. The20%uniform attenuation case is a small declared sensitivity, not a forest irradiance estimate. Ideal mechanical parking is an optimistic assumed anchor; actual static traction and braking require tests. Powered holding and no brake retain failure/rollback, but the2m rollback is a failure indicator, not a dynamic rollback prediction.

## Procedure
Preregistered source and producing manifest: [budget manifest](../../results/afton-power-budget/manifest.json). Python3.15.2, standard-library allocation and SVG generation; no electrical hardware. Run from the lab root into an empty directory:

    python -m experiments.afton_power_budget --output results/afton-power-budget

## Observations and raw results
Nine operating states are retained in [raw allocations](../../results/afton-power-budget/budget.json). All values below are assumed bus-side W, including rail conversion; motor excluded. Sensing, image processing and Wi-Fi transfer share the inclusive compute allocation rather than adding independent watts.

| State | Controller | Compute | Carrier | Bleed | ESC/BEC | Steering | Hold | Total W |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| driving | 1.078 | 4.706 | 0.059 | 0.029 | 0.030 | 0.150 | 0.000 | 6.056 |
| parked_awake | 1.078 | 4.706 | 0.059 | 0.029 | 0.030 | 0.000 | 0.000 | 5.906 |
| sleep | 0.035 | 0.006 | 0.012 | 0.000 | 0.000 | 0.000 | 0.000 | 0.057 |
| boot | 1.078 | 7.059 | 0.059 | 0.029 | 0.030 | 0.000 | 0.000 | 8.259 |
| shutdown | 1.078 | 3.529 | 0.059 | 0.029 | 0.030 | 0.000 | 0.000 | 4.729 |
| holding | 1.078 | 4.706 | 0.059 | 0.029 | 0.030 | 0.000 | 2.000 | 7.906 |
| sensing | 1.078 | 4.706 | 0.059 | 0.029 | 0.030 | 0.000 | 0.000 | 5.906 |
| image_processing | 1.078 | 4.706 | 0.059 | 0.029 | 0.030 | 0.000 | 0.000 | 5.906 |
| wifi_transfer | 1.078 | 4.706 | 0.059 | 0.029 | 0.030 | 0.000 | 0.000 | 5.906 |

Totals additionally include0.004W equivalent reserve leakage. In the mission, that term is removed from the bus budget and actual capacitor leakage is deducted from storage. The Pi rail1kΩ bleed is25mW before conversion. Carrier overhead covers unresolved safety logic, power IC quiescent draw, pack balance/bias and INA226. Old REG2 is excluded. Camera/SD/Pi Wi-Fi are included in4W run. Current estimates are mostly assumptions despite a specific candidate BOM.

![Assumed state budget](../../results/afton-power-budget/power-budget.svg)

![Actual browser capture](../../results/afton72-captures/budget.jpg)

## Failures and exclusions
No state excluded. Historical load aggregates do not establish exact individual currents. Seven allocation tests passed; independent review found no budget arithmetic or double-counting blocker.

## Interpretation
Awake parked electronics require5.906W at the bus and driving electronics6.056W before the motor. Keeping the parked reference awake72h would require about425Wh, compared with29.4Wh modeled P126 harvest over the mission. A short route can still complete by using initial storage and repeated shutdown/recharge.

## Next steps
1. Qualify the actual battery, charger reset/defaults, protection and full shutdown reserve before charging-enabled hardware work. Measure usable energy, current, voltage sag, cell limits and dawn recovery.
2. Verify passive or mechanical slope holding, including loss of all electrical power. The assumed ideal anchor is a major feasibility condition.
3. Measure controller, compute/camera/Wi-Fi and transition currents. Test ESP-coordinated compute power switching; lowering awake time is more useful here than merely reducing payload mass.
4. Measure actual motor/gearing torque-speed-current, ESC/BEC/servo consumption, traction and rolling resistance on representative grades. Calibrate electrical and motion models together; retain stall/rollback controls.
5. Measure route panel orientation, irradiance and shading. A larger panel improves energy but adds mass and cannot cure traction or parking failure. Revisit storage only after loss and load measurements.
