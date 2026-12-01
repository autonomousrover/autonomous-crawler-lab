# 002 — Drive, steering, navigation and lost-link response

Status: executed model experiments, not firmware or physical-vehicle validation.

## Method and assumptions

SciPy Radau integrates a brushed DC motor winding (L di/dt = V duty − Ri − Keω), rotor inertia, geared wheel load, bounded tire-slip force and vehicle motion. A PI speed loop has duty saturation and anti-windup. Inputs are explicitly assumed: 7.4 V, R=2.4 Ω, L=1 mH, Kt=Ke=0.002 SI, 90:1 reduction, 55% gear efficiency, 30 mm radius, 1.04 kg. These are not measured RC180 motor constants or a validated stock ESC. The rigid-body and motor experiments are separate models, not a synchronized co-simulation.

A kinematic bicycle follows a sinusoidal route at 0.2 m/s with 155 mm wheelbase, pure-pursuit steering, 90 ms servo response, ±0.45 rad steering and 150°/s rate bound. Heading and between-fix wheel odometry are idealized. GNSS fixes update near 3 Hz; Gaussian noise sigma is per coordinate, not the receiver’s CEP specification. Twenty random seeds per noise level test sensitivity. Cross-track here is the vertical curve residual y−path(x), not exact perpendicular distance to the curve. Between-fix odometry integrates the previous actual speed, including zero while stopped. A three-second fix dropout instantaneously stops commanded motion in the kinematic model after fix age exceeds 0.7 s; recovery automatically resumes in this numerical model only, not an approved operational policy.

## Electromechanical results

| Scenario | Final speed (m/s) | Peak motor current (A) | Input energy, 8s (J) |
| --- | ---: | ---: | ---: |
| flat | 0.198 | 1.216 | 3.18 |
| grade15 | 0.192 | 1.265 | 27.10 |
| grade30 | 0.187 | 1.827 | 68.97 |
| low_traction | -16.821 | 2.939 | 77.52 |
| low_battery | 0.196 | 0.988 | 2.94 |
| kill_flat | 0.054 | 1.216 | 2.32 |
| kill_downhill | 0.349 | 1.173 | 0.72 |

The kill experiments remove electrical drive at 4.5 s. The freewheel/current-decay approximation does not establish braking performance or transient voltage: those require the actual ESC and electrical protection circuit. Negative downhill speed or continued motion is a failed stop condition. The gearbox loss is now passive in both motoring and backdrive and smoothly regularized near stall. A regression checks nonnegative loss power in all quadrants and continuity through stall; the earlier piecewise branch caused a solver failure at the 30° start. Open-circuit current decay remains an assumed 2 ms exponential, not a self-consistent winding/flyback circuit or complete energy-conservation ledger. Unbounded rigid-ground downhill speeds must not be extrapolated to a real vehicle.

## Navigation sensitivity

| Per-axis assumed sigma (m) | Independent seeds | Median RMS cross-track (m) | 95th percentile RMS (m) |
| --- | ---: | ---: | ---: | ---: |
| 0.02 | 20 | 0.008 | 0.010 |
| 0.50 | 20 | 0.149 | 0.210 |
| 1.50 | 20 | 0.342 | 0.600 |

![Drive and navigation sensitivity](../results/drive_navigation/drive-navigation.png)

GNSS at property-scale accuracy cannot by itself establish centimetre trail clearance. These results are optimistic in using ideal heading and odometry; they do not validate canopy reception, RTK, perception, map accuracy or real servo control. The 35 mm corridor metric in JSON is an illustrative test threshold, not an approved route requirement.

## Wi-Fi now, cellular later

The control contract uses timestamped commands, sequence numbers, a freshness timeout and local motor permission independently of transport. The numerical watchdog calculation includes one 20 ms control period. At 0.2 m/s, a 0.3 s timeout permits up to 0.064 m travel before braking; at assumed 0.5 m/s² braking deceleration total modeled stop distance is 0.104 m. Neither deceleration nor latency is measured. Cellular later changes delay/jitter/outage inputs rather than actuator authority. Radio propagation and a real modem are not simulated in this batch.

## Reproduce and measure next

`MPLCONFIGDIR=/tmp/crawler-mpl XDG_CACHE_HOME=/tmp/crawler-cache .venv/bin/python -m experiments.drive_navigation`

Seven motor CSV traces, eight single-seed navigation traces, 60 individual Monte Carlo trial summaries and aggregates by noise, watchdog cases and all assumed motor parameters are recorded under `results/drive_navigation/`. Measure winding resistance, no-load/stall current, gear ratio, speed/torque, PWM-neutral/brake behavior and servo dynamics. A physical motor kill must be evaluated for rollback; do not treat energy removal as a parking brake.

Sources: [SciPy solve_ivp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html), [u-blox MAX-M10S datasheet](https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf).
