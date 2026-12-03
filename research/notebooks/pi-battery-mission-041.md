# Twenty-one-day switched Pi and shared-battery mission

## Question
Which Pi wake policies and complete shared battery packs satisfy common useful observation and finite-route progress goals with fixedP126 harvest?

## Hypothesis
Preregistered in [the design](../../docs/plans/2026-12-03-pi-wake-battery.md) before execution. Bounded work should improve service under fixed solar input; added storage may bridge dark intervals but cannot repair persistent energy deficits. Selection requires>=90% of daylight30s tasks within30min, the187.5m route completed within21d, no unserved critical load, no parking/shutdown failure and energy residual<1e-7Wh. These are declared study targets, not physical product requirements.

## Inputs and assumptions
[Protocol](../../configs/pi-wake-battery/protocol.json), [pack evidence](../../configs/pi-wake-battery/packs.json) and [consumer audit](../sources/pi-wake-battery/input-audit.md) retain epistemic classes and uncertainties. Common21d start2022-09-07T00:00-05 at44.8417N/92.7707W/218m; pvlib Ineichen clear-sky atmosphere and body-fixed P126 orientation. Unshaded panel is a separate optimistic condition. One shared battery80% nominal usable energy; equal initial3.552Wh is primary. Equal80%SOC deliberately grants larger packs extra energy and is separate. All cases start with the same actual20F reserve energy0.025Wh. Charging remains hypothetical1.26W cap/90% efficiency/taper, unchanged with pack size. No manufacturer-approved autonomous installed charging, voltage/sag curve, measured drivetrain, verified parking or reserve cold-start circuit.

## Procedure
Reproduce both unchanged03872h references first, then72main cases (6packs×3policies×2courses×2initializations) plus20targeted cases, within the preregistered24target limit. [Manifest](../../results/pi-wake-battery/manifest.json) records producing029c86a (executed model/input bytes identical to source loaded55e472d), exactPython3.15.2/pvlib0.16.1/NumPy2.5.5/pandas3.1.2/SciPy1.18.1/Matplotlib3.11.2/h5py3.16.0 and18input/191output hashes. To reproduce the historical041 run, checkout its producing source and run `python -m experiments.pi_battery_mission --output results/pi-wake-battery` into an absent directory. Original038results and versions remain unchanged.

Old fixed70/20%SOC, bounded actual-Wh admission and a conservative6h harvest gate share521 daylight requests and30min deadlines. Forecasts cannot supply stored energy. Normal main-bus shutdown is budgeted; the20F bank is a qualified backup whose actual leakage/refill persists through nights/outages. C integrates a fault-free Pi plant with ideal fresh GNSS, periodic requests, stale-plan motion inhibition and known stall/slip latching; A separately tests diagnostic/cloud/fault contracts. Coarse parked integration is clipped at60s solar boundaries, finer2s motion and0.5m route boundaries. A1s/30s representative comparison checks sensitivity. All battery/cap/position/observations persist with no daily reset.

## Observations and raw results
Both72h references reproduce exactly for distance,PV/load/storage,shutdown/restart count and all Pi phases. The prior always-requested Pi is powered3.498h of72h; six recharge-to-stop windows are30.04–33.34min, not continuous operation. New92cases retain4,290,284exact rows. Independent audit gives maximum step residual4.97e-15Wh and cumulative3.44e-11Wh; every input/output/source hash, bounds, actual-dt leakage and task timing was reviewed; the retained fixed-SOC continuity defect below is explicitly excluded from successful-work claims in [the audit](../evidence/piwake-final-audit.md).

The [complete comparisonCSV](../../results/pi-wake-battery/comparison.csv), [summaries](../../results/pi-wake-battery/summary.json), original viewer data, compressed exact steps and events are immutable evidence. Publication uses a separately labeled compact replay, never substitutes sparse plotted power for integratedWh. Selected Afton outcomes alongside the separately executed042 followup:

| Pack | Policy | Environment | InitialWh | Total kg | On-time tasks | Completion h | Longest energy wait h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| redcat750 | bounded | clear | 3.552 | 1.396 | 85.2% | 11.61 | 12.60 |
| redcat750 | bounded | lowharvest_recovery | 3.552 | 1.396 | 72.0% | 11.61 | 84.38 |
| redcat750 | service_first | clear | 3.552 | 1.396 | 85.2% | 11.76 | 12.60 |
| redcat750 | service_first | lowharvest_recovery | 3.552 | 1.396 | 72.0% | 11.76 | 84.38 |
| gens850 | bounded | clear | 3.552 | 1.396 | 94.2% | 11.61 | 9.08 |
| gens850 | bounded | lowharvest_recovery | 3.552 | 1.396 | 79.7% | 11.61 | 67.83 |
| gens850 | service_first | clear | 3.552 | 1.396 | 94.2% | 11.76 | 9.08 |
| gens850 | service_first | lowharvest_recovery | 3.552 | 1.396 | 79.7% | 11.76 | 67.83 |
| gens1500 | bounded | clear | 3.552 | 1.411 | 99.0% | 11.57 | 9.08 |
| gens1500 | bounded | lowharvest_recovery | 3.552 | 1.411 | 88.5% | 11.57 | 44.93 |
| gens1500 | service_first | clear | 3.552 | 1.411 | 99.2% | 11.83 | 9.08 |
| gens1500 | service_first | lowharvest_recovery | 3.552 | 1.411 | 88.7% | 11.83 | 44.93 |
| gens2200 | bounded | clear | 3.552 | 1.451 | 99.0% | 11.66 | 9.08 |
| gens2200 | bounded | lowharvest_recovery | 3.552 | 1.451 | 93.7% | 11.66 | 19.12 |
| gens2200 | service_first | clear | 3.552 | 1.451 | 99.2% | 11.84 | 9.08 |
| gens2200 | service_first | lowharvest_recovery | 3.552 | 1.451 | 93.9% | 11.84 | 19.12 |
| gens3300 | bounded | clear | 3.552 | 1.516 | 99.0% | 11.74 | 9.08 |
| gens3300 | bounded | lowharvest_recovery | 3.552 | 1.516 | 99.0% | 11.74 | 9.08 |
| gens3300 | service_first | clear | 3.552 | 1.516 | 99.2% | 12.15 | 9.08 |
| gens3300 | service_first | lowharvest_recovery | 3.552 | 1.516 | 99.2% | 12.15 | 9.08 |
| gens5000 | bounded | clear | 3.552 | 1.562 | 99.0% | 11.74 | 9.08 |
| gens5000 | bounded | lowharvest_recovery | 3.552 | 1.562 | 99.0% | 11.74 | 9.08 |
| gens5000 | service_first | clear | 3.552 | 1.562 | 99.2% | 12.19 | 9.08 |
| gens5000 | service_first | lowharvest_recovery | 3.552 | 1.562 | 99.2% | 12.19 | 9.08 |

Clear850bounded completes491/521tasks (94.2%) and the route at11.61h from midnight; the same pack under3days10%harvest reaches79.7%, with a completed67.83h energy wait before useful work resumes.2200bounded reaches93.7% through that spell;3300reaches99.0%. Wait records distinguish energy threshold recovery/subsequent useful admission from right-censored horizon waits. Some old fixed-SOC large-pack waits take48–72h; other source/motor combinations exceed72h. Waiting always pays controller/poll/protection/conversion/cap leakage and explicit parking assumptions.

### Later solar cycles and source energy
The [exact cycle diagnostics](../evidence/piwake-cycle-analysis.json) retain72h,7d and final positions/storage/initial-origin energy plus the343requests issued afterday7. Afterday7 is not automatically solar-only: the5000mAh equalSOC Afton comparator retains up to9.615Wh initial-origin storage atday7.042synthetic equalWh cases retain only about0.000006Wh clear or0.00015–0.00029Wh after the low-harvest spell atday7, and still fail90%later service. This isolates a recurring solar/work allocation problem rather than an advantage from a larger starting charge. Initial-origin draw and solar/load integrals have explicitly different storage/bus boundaries.

## Failures and exclusions
All20targeted cases remain. Charging-inhibited and higher whole-board sleep cases never admit Pi work under the fixed48h reserve; this is a conservative stored-energy gate, not proof that direct solar can never power a task. Aged12.6F reserve inhibits admission. Low torque stops at1.5m; low traction0m. Active hold and no-brake controls lose parking and retain rollback indicators rather than successful motion. Shade40% service is53.9% for850; woodland harvest is not known. No mechanical failure is repaired by a Pi wake.

A deeper review found15 late tasks across12 retained fixed-SOC records resume partial work after power isolation without a checkpoint model. This is a task-continuity defect, not evidence of valid resumed work. None inflates on-time service/selection, but total completed-task and fresh-plan-driven distance claims for affected comparator records are conditional and must not be used as qualified performance. The original results remain unchanged; a failing regression reproduced in-flight work remaining `running` after forced shutdown, and the subsequent code guard marks it failed and clears partial work for future runs. Bounded/service-first production cases are unaffected.

The bounded synthetic course reaches10.26km with850 but serves only42.6% of common observation deadlines. Fixed-SOC and conservative forecast policies also miss service targets; bigger initialSOC must not be mistaken for sustainable solar performance. This is a policy interaction: motors can consume incoming energy before a pending task reaches admission. Preserve it as a negative finding;042 tests service priority separately rather than rewriting041. The synthetic course repeats grade/orientation samples as a continuously rising invented path, with no descent, teleport or storage reset; it is not an extended surveyed Afton trail.

## Interpretation
Bounded Pi sessions substantially improve finite-route service compared with waiting for70%SOC and then leaving the Pi on. The smallest manufacturer-documented candidate passing the clear Afton target is850mAh;2200mAh is the smallest tested pack passing both clear and the declared3day low-harvest Afton target. Neither is a qualified hardware selection. Protected48h control reserve is approximately3.33Wh, explaining why tiny packs leave little discretionary energy. Bigger batteries add a buffer; they do not create moreP126 harvest or automatically justify more charge current. Before comparing distance, inspect task service and initialenergy.

## Limitations
Models are deterministic/uncalibrated and do not establish climbing,payload,charging,braking,network or firmware acceptance. The original187.5m route clamps at its endpoint; post-completion time is mostly parked service. No tested synthetic policy should be called sustained90%service. Typical timestep variation changes850completion by5.8min, service by1/521tasks andPV by0.044Wh (~0.023%); selection verdict is unchanged, but minute-level ETA is not robust. Clear skies are not measured weather/woodland exposure. Initial/solar consumed fields are energy delivered to the common bus before cap-charge loss; stored-source draws are separately labeled. No permanent solar balance or year-round endurance follows from a21d historical-season run.

## Next steps
Use042 to quantify task priority rather than claiming041max-distance cases meet common service. Bench-qualify actual battery/charging/protection,reserve and unpowered slope holding; measure whole-board sleep/poll and bounded task energy first, then calibrated motor/gearing/traction and forest irradiance. A higher real sleep draw can make the fixed48h reserve infeasible regardless of Pi switching. Hardware gates remain pending.
