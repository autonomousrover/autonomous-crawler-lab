# Energy, solar, compute supervision and task scheduling — version one

Executed 2026-12-01 with Python 3.11 and pvlib 0.16.1. These are numerical experiments with explicit assumed inputs. No crawler, battery, ESP32, GNSS receiver, Wi-Fi link, Pi, solar panel or external power switch was measured or operated. The results test the model's consequences and software invariants; they do not establish working hardware.

## Reproduce and inspect

From the lab repository, with its dependencies installed:

```sh
.venv/bin/python -m pytest tests/test_energy_compute.py -q
MPLCONFIGDIR=/tmp/crawler-lab-mpl XDG_CACHE_HOME=/tmp/crawler-lab-cache .venv/bin/python -m experiments.energy_compute --output results/energy_compute
```

The runner exposes `run(output_dir: pathlib.Path)` and returns a JSON-serializable summary. The versioned inputs are [configs/energy_compute.json](../configs/energy_compute.json); each run also saves an `inputs.json` copy. [summary.json](../results/energy_compute/summary.json) holds the results. CSVs preserve every battery step, supervisor state, CPU job, solar input and sensitivity point. Four PNGs show SOC, panel/duty sensitivity, state transitions and scheduling deadline failures.

The batch contains **45 PV operating points, 28 battery scenarios, eight Pi cycle cases, seven supervisor scenarios, four CPU workloads and two offload latency cases**. Battery integration uses 10 s steps, Pi energy is averaged from 1 s states, supervision uses 1 s steps, and scheduling uses 1 ms ticks. There are 14 passing tests covering conservation, reserve bounds, PV limiting cases, transition energy, clean/forced power cuts, finite retries, physical switch faults, primary-controller continuity and CPU overload.

## Inputs and energy ledger

The baseline battery is **5.55 Wh nominal**, calculated as an illustrative 7.4 V × 0.75 Ah candidate. Its actual usable energy, chemistry, internal resistance and protection behavior are unknown. The model treats nominal energy as capacity, starts at 90%, and stops battery discharge at a 20% reserve. This gives 3.885 Wh between initial state and reserve, before an assumed 92% discharge efficiency. Charging is 90% efficient and limited to an assumed 1.5 W at the bus. These assumptions are not a battery charging prescription. Hypothetical 22.2 and 74 Wh batteries receive four additional no-solar comparisons each; their added mass and altered vehicle behavior are not modeled.

The load assumptions are 20 W while moving, 0.5 W while idle, 50% moving duty in a 120 s cycle, 0.85 W for the continuously active ESP32/Wi-Fi/GNSS group, and 0.4 W for other electronics. Pi load assumptions are 6 W for a 30 s boot, 4 W while running, 3 W for a 10 s shutdown, and 0.01 W after the external supply switch opens. `esp32_only` means an installed Pi is switched off; the 0.01 W allowance remains. These numbers are neither component specifications nor measured current profiles.

This model is **independent from the drive/navigation dynamics**, rather than a co-simulation. The 20 W moving assumption is not inferred from the vehicle model, its motor copper losses, or its simulated mechanical work. No capacity or power estimate has been validated for the 1:18 chassis.

Solar serves the DC bus first. Remaining demand removes battery energy divided by discharge efficiency; remaining solar charges the battery after its charge-power limit and charge efficiency. Capacity overflow is curtailed. Demand that cannot be served above reserve is recorded as `unserved_wh`. The global ledger is

`initial stored energy + solar bus energy = final stored energy + served load + curtailed energy + conversion losses`.

A battery at reserve may charge during later idle or sunny intervals, while still having missed an earlier load. **The runtime budget is the first interval with unserved load**, not the duration of the full 24 h trace. The model does not automatically redesign the drive/Pi schedule after reserve is reached. An energy-policy simulation and a supervisor simulation are reported separately. The 20% reserve could theoretically sustain only the assumed 0.85 W primary group for about **1.20 h**, including discharge efficiency, if all other loads were removed. That is an energy arithmetic bound, not guaranteed emergency endurance or a pack protection mechanism.

## Battery and Pi comparisons

For the 5.55 Wh baseline without solar, reserve is first reached after approximately:

| Compute policy | Mean Pi demand over 24 h | First unserved-load time |
| --- | ---: | ---: |
| ESP32 primary, Pi supply off | 0.010 W | 18.50 min |
| Pi always powered, including initial boot | 4.001 W | 13.50 min |
| Pi useful RUNNING duty 10%, 900 s cycle | 0.642 W | 16.67 min |
| Pi useful RUNNING duty 25%, 900 s cycle | 1.240 W | 16.33 min |

Useful duty excludes boot/shutdown. At 10%, each 900 s cycle includes 30 s boot, 90 s useful work, 10 s shutdown and 770 s externally off; at 25%, useful work is 225 s and the off interval is 635 s. The small pack reaches reserve during the first few cycles, so initial transition timing matters. Mean power is the whole trace's hypothetical schedule, not a promise that the battery can supply it for 24 h.

A conservative sleep interval that repays **all** boot/shutdown energy from avoided 4 W running load is **52.63 s**: `(6×30 + 3×10)/(4−0.01)`. A comparison over equal total wall time also credits the power that an always-on Pi would have consumed during those 40 transition seconds; that break-even externally off interval is **12.53 s**: `((6−4)×30 + (3−4)×10)/(4−0.01)`. These bounds apply to the assumed powers; neither includes workload loss, storage wear, transition reliability or latency cost. Eight additional 120/300/900/1800 s cycle cases quantify how frequent transitions raise mean demand.

## Solar model and packaging

The code actually calls `pvlib.irradiance.get_total_irradiance` and `pvlib.pvsystem.pvwatts_dc`. The first computes plane-of-array irradiance for an assumed horizontal panel and explicit synthetic sun geometry, GHI, DNI and DHI; the second computes DC power from plane-of-array irradiance and an **explicit cell-temperature input**. `cell_c` is the PVWatts cell/module-temperature approximation, not ambient air temperature. The coefficient is assumed −0.004/°C, with 90% panel-to-bus conversion efficiency applied separately.

The operating-point sweep uses 5/10/20 W nameplate powers, 0/100/300/600/1000 W/m² plane-of-array irradiance and 25/45/60°C cell temperatures. A 10 W panel gives 10 W DC at 1000 W/m² and 25°C, and 8.6 W DC at 60°C under the same irradiance. These are PVWatts calculations, not panel measurements.

Battery scenarios compare no panel, 5/10/20 W under a synthetic 06:00–18:00 sinusoidal daylight curve peaking at 800 W/m² GHI, and a 10 W panel under a separate constant 100 W/m² stress case. Mission clock starts at 08:00; PV cell temperature remains an assumed 45°C. `assumed_solar_inputs.csv` records the full inputs. The synthetic daily delivered bus energies are approximately 25.30/50.60/101.21 Wh for 5/10/20 W; the constant low-irradiance case yields 19.87 Wh/24 h. These full-day figures do not imply uninterrupted load delivery. In the 10% Pi case, first unserved load moves from 16.67 min without solar to 30.83 min with the assumed 20 W profile.

No site, latitude, real weather, season, tree canopy, vehicle attitude, partial-shading electrical mismatch, dust, reflections, thermal lag or charger MPPT behavior was inferred. The 100 W/m² case is an irradiance assumption, not a validated description of forest shade. Route shade measurements must replace these inputs.

At **assumed 20% STC module efficiency**, 5/10/20 W require approximately **0.025/0.050/0.100 m²** of active panel area. The provisional 218 × 130 mm mini chassis has only 0.02834 m² of bounding footprint, not free roof area. Panel area is therefore about 0.88/1.76/3.53 times that footprint before inactive margins, wiring and mounting. Even 5 W could be awkward; 10–20 W likely imply deployed panels, outriggers, a larger carrier or stationary docking. The model does not price or validate those arrangements, extra mass, wind loading or rollover effect.

Primary API sources, consulted 2026-12-01: [pvlib PVWatts DC](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.pvsystem.pvwatts_dc.html), [pvlib total irradiance](https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.irradiance.get_total_irradiance.html). Library behavior supports the computation; it does not validate the assumed hardware inputs.

## ESP32 primary and externally switched Pi

The software state model implements `OFF → BOOTING → RUNNING → SHUTTING_DOWN → COOLDOWN → OFF`, plus a latched `FAULT`. Healthy work requests occur every 180 s, with 30 s boot and 60 s useful work, independently of the energy model's 900 s schedules. The ESP32/Wi-Fi/GNSS group remains on throughout each 600 s supervisor experiment. Normal Pi-off periods preserve the ESP32's drive-permit output. Kill, low battery and latched compute/power faults revoke it. This output is a Boolean model, not a demonstrated motor stop or independent safety circuit.

The seven cases are:

| Case | Result under assumed plant behavior |
| --- | --- |
| Normal work cycles | Four boots requested; three acknowledged supply cuts by 600 s; fourth Pi is running at the endpoint |
| Boot never ready | 45 s boot timeout, 10 s cooldown, at most three failed boots, then latched FAULT and supply command off |
| Shutdown never acknowledged | 20 s shutdown timeout, explicitly flagged forced cut, then FAULT |
| Stale heartbeat | Heartbeats stop at 60 s; after 8 s staleness, drive permission is removed and clean shutdown requested, ending in FAULT |
| Operator kill | Kill at 80 s immediately removes drive permission and requests clean shutdown; ends in FAULT |
| Low battery | Assumed input drops from 80% to 20% at 80 s, crossing a 25% boot threshold; clean shutdown and no restart |
| Switch stuck on | Shutdown acknowledgment arrives, command goes off, but assumed physical power remains on; independent power-good detects mismatch and latches FAULT |

A clean shutdown cut requires a distinct acknowledgment, not just a heartbeat. Normal cuts are never issued before acknowledgment. Hung boot or shutdown uses an explicitly flagged forced cut; it can corrupt storage and is not equivalent to clean shutdown. The welded-switch case keeps physical Pi consumption at an assumed conservative 4 W even after the off command; software cannot open the failed switch. CSVs preserve `commanded_pi_power` separately from `physical_pi_power`, actual modeled `pi_w`, `shutdown_ack`, `forced_cut`, `motor_enable`, retry counts and the continuously active primary group. Fault reset, power-good wiring, actual switch/ack reliability, brownouts, malformed/stale acknowledgments and loss of primary power remain unmodeled.

## Scheduling and Pi offload

The CPU model runs preemptive earliest-deadline-first on one abstract execution lane, with no scheduler overhead. Assumed periodic jobs are: control 2 ms/20 ms, supervisor 1 ms/20 ms, GNSS UART 20 ms/100 ms, Wi-Fi 8 ms/100 ms, and telemetry 4 ms/500 ms; each relative deadline equals its period. This is not an implementation of FreeRTOS, the ESP32 Wi-Fi stack or a UART driver, and the execution times are not measured worst cases.

At the baseline, offered load is 43.8% and all 1,220 eligible jobs meet deadlines over 10 s. Doubling every execution time gives 87.6%, also with zero misses. At 4× and 6×, offered load exceeds capacity (175.2% and 262.8%); 1,212 jobs miss deadlines in each overloaded case. Detailed CSVs include releases, absolute deadlines, completion times, pending work and response times. This finite-horizon result does not prove schedulability under interrupts, blocking I/O, Wi-Fi bursts, multicore interference or timing jitter.

Offload assumes 0.12 s request/upload, 0.25 s inference, and 0.03 s reply. A ready Pi returns in 0.40 s, meeting an assumed 1.0 s perception deadline. An externally off Pi adds 30 s boot and takes 30.40 s, missing that deadline. The ESP32 must therefore execute its control/stop responsibilities without waiting for a cold Pi, and wake the Pi before a perception task is required. Inference accuracy, model memory, thermal throttling, Wi-Fi transfer performance and image processing are not evaluated.

## Measurements needed next

Record usable pack Wh and voltage sag under moving, stalled, idle, boot and radio-transmit loads. Measure actual Pi boot/shutdown latency distributions, off-state draw, clean-ack behavior and external-switch physical power feedback. Measure ESP32 execution times and missed deadlines while Wi-Fi and GNSS operate together. Log panel irradiance and temperature along the intended route at candidate mount angles. Couple those measured traces to the dynamics and controller only after clock, electrical boundary and energy accounting agree. None of this model establishes charger/pack compatibility, wiring safety, protected reserve availability, or field autonomy.
