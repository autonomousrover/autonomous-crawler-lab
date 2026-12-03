# Protect observation service before discretionary motion

## Question
Does giving pending useful tasks priority over discretionary motor energy remove the retained041starvation interaction?

## Hypothesis
Prospectively preregistered after early041traces and before042implementation/run. Same521requests,30min deadlines,initial3.552Wh,P126,48hcontrol reserve,21d horizon and90%Afton service target. Defer propulsion while a pending task awaits actual energy; expect improved service at a distance cost, without inventing harvest or suppressing requests.

## Inputs and assumptions
The bounded [24-case protocol](../../configs/pi-wake-battery/service-priority.json) covers all6packs×Afton/synthetic×clear/3day10%harvest recovery. All041electrical/drive/parking/charging assumptions remain. The single source change gates motor permission on pending service; pure task admission is shared with039. NumPy Fortran-contiguous solar columns change memory layout only. No GNSS/cloud fault simulation or hardware acceptance is added.

## Procedure
At producing sourceccd880e run `python -m experiments.pi_service_priority --output results/pi-service-priority` into an absent directory. [Manifest](../../results/pi-service-priority/manifest.json) pins exact source,versions,inputs and outputs. The new pending-service regression first failed with identical service counts, then passed with more useful/on-time work, less distance, identical initialWh, identical fixed fixture harvest and energy closure.041datasets are preserved byte-exact.

## Observations and raw results
[Full summaries](../../results/pi-service-priority/summary.json) and [comparison](../../results/pi-service-priority/comparison.csv) retain all24cases. On the real Afton segment,850clear serves94.2%;2200serves93.9% through the3daylow-harvest spell and is the smallest tested pack passing both target environments.3300reaches99.2% in both. These are modeled finite-route outcomes with much of the horizon parked after completion.

On the synthetic course,850service-first improves on-time service42.6%→58.2% and reduces distance10.26→8.99km versus equal-initialWh041bounded. No tested pack reaches90%synthetic service; the5000mAh endpoint reaches7.97km/59.1%clear. Larger capacity cannot supply repeated motor and service demand without a planned solar energy allocation. Under the3day low-harvest spell, service-first synthetic waits about90–92h before recovery; a48–72h wait is not enough in those modeled states. Raw wait records retain completed versus horizon-censored waits and subsequent useful-task times.

### Later solar cycles and source energy
The [exact cycle diagnostics](../evidence/piwake-cycle-analysis.json) retain72h,7d and final positions/storage/initial-origin energy plus the343requests issued afterday7. Afterday7 is not automatically solar-only: the5000mAh equalSOC Afton comparator retains up to9.615Wh initial-origin storage atday7.042synthetic equalWh cases retain only about0.000006Wh clear or0.00015–0.00029Wh after the low-harvest spell atday7, and still fail90%later service. This isolates a recurring solar/work allocation problem rather than an advantage from a larger starting charge. Initial-origin draw and solar/load integrals have explicitly different storage/bus boundaries.

## Failures and exclusions
Exclude no cases.750reference fails the90%Afton target;850/1500fail it under lowharvest;2200/3300/5000pass that finite-route target. All synthetic service targets fail despite improved counts. Failure is useful policy evidence, not an excuse to hide requests,resetstorage,teleportterrain or weaken acceptance. Manufacturer installed-charging restrictions and unqualified reserve/parking/current paths remain.

## Interpretation
A local ESP32 should bound Pi sessions and retain ultimate motor/power authority; pending service priority is useful but insufficient for sustained moving service. The model supports850as a clear-sky bench candidate,2200as the smallest tested low-harvest-buffer candidate, and3300as a stronger service-margin sensitivity. It supports no pack as a complete autonomous hardware design and no tested policy as90%-service continuous uphill endurance. A one-pack software budget can separate task/control/motor allocations without adding a fictitious battery.

## Limitations
Only the declared finite scenarios were tested. Stated nominal/usable energy,mass allowances,whole-board powers,drive torque/traction and ideal parking remain uncertain. The source-origin/cycle analysis separates later solar input from larger equalSOCstarting energy. Two input-identical policies may harvest slightly different actualPOA because their panel position/attitude evolves differently; no extra panel was assigned. No qualified charge algorithm,physical vehicle trial or year-round energy balance was established.

## Next steps
Choose measurements before purchasing/redesign: qualify pack+charge+protection and isolated Pi switch/reserve, measure complete sleep/poll and useful task energy, verify unpowered holding and actual wheel drive, and survey route irradiance. Then preregister a motor energy allowance that protects upcoming observation service, potentially adapting observation work/frequency to measured need. Do not keep enlarging a battery to hide a negative recurring energy budget.
