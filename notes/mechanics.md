# 001 — Mechanics, traction and packaging

Status: executed numerical experiment; uncalibrated model, not a tested crawler.

## Question

How do grade, tire friction, root height and raised payload change a generic mini-crawler’s motion?

## Tool and configuration

MuJoCo 4.0.1. Geometry uses 155 mm wheelbase and 60 mm tire diameter as published for a candidate Redcat Ascent-18; it is not a complete Redcat model. Track 110 mm, chassis 0.60 kg, four wheels 0.05 kg each, four suspension carriers 0.01 kg each and payload 0.20 kg produce 1.04 kg total assumed mass. Torque limit 0.08 Nm per wheel, wheel target 9 rad/s, spring 300 N/m, damping 3 Ns/m, 2 ms timestep, 4 s duration. All mass, inertia, drive, contact and suspension parameters need measurement.

The four independent slide springs are a simplifying surrogate, not a replica of the stock live-axle suspension. Tire contacts are rigid cylinders with Coulomb friction and small rolling/torsional friction; soil deformation, tread, compliance, real steering and differential gearing are absent. The separate bicycle model below handles steering.

## Method

Run 12 grade/friction cases, three roots and six side-slope/payload cases. Start at rest with unloaded wheel geometry touching the plane, apply the wheel-speed torque controller immediately and include the initial contact transient. A previous unpowered 0.5 s settling interval let uphill cases roll downhill before scoring; the current regression test prevents that artifact. In MuJoCo the plane collision is infinite; its size is only rendering extent.

The analytical traction-margin diagnostic uses rolling coefficient 0.03 and is not the same as MuJoCo’s contact rolling-friction length. It is a separate idealized bound. Reported distance is longitudinal displacement projected along the incline; side-slope displacement is separately available in CSV. “Overturned” in the JSON means peak world tilt exceeds 65°, a proxy, not confirmed persistent rollover.

## Results

| Case | Travel (m) | Peak world tilt (°) | Tilt >65° |
| --- | ---: | ---: | --- |
| grade_0_mu_0.35 | 1.056 | 2.2 | no |
| grade_0_mu_0.6 | 1.062 | 2.6 | no |
| grade_0_mu_0.9 | 1.064 | 2.7 | no |
| grade_10_mu_0.35 | 0.927 | 12.3 | no |
| grade_10_mu_0.6 | 0.951 | 13.0 | no |
| grade_10_mu_0.9 | 0.954 | 13.3 | no |
| grade_20_mu_0.35 | -1.047 | 22.4 | no |
| grade_20_mu_0.6 | 0.827 | 23.3 | no |
| grade_20_mu_0.9 | 0.843 | 23.6 | no |
| grade_30_mu_0.35 | -15.444 | 33.2 | no |
| grade_30_mu_0.6 | -0.071 | 33.4 | no |
| grade_30_mu_0.9 | 0.662 | 33.9 | no |
| root_0.01 | 1.051 | 5.6 | no |
| root_0.02 | 1.012 | 8.3 | no |
| root_0.03 | 0.382 | 12.4 | no |
| cross_15_payload_0.03 | 0.000 | 17.5 | no |
| cross_15_payload_0.14 | -0.000 | 20.8 | no |
| cross_25_payload_0.03 | -0.000 | 29.4 | no |
| cross_25_payload_0.14 | -0.000 | 134.7 | yes |
| cross_35_payload_0.03 | -0.000 | 40.9 | no |
| cross_35_payload_0.14 | 0.000 | 146.4 | yes |

![Mechanical sensitivity experiments](../results/mechanics/mechanics.png)

## Interpretation

Negative distance is a failed climb/rollback outcome, not a successful navigation result. Raising the same payload increases the overturning moment; the high-CG cases expose sensitivity even when the total mass is unchanged. Root crossing depends on torque, contact geometry and underbody clearance as well as wheel diameter. These sweeps identify what to measure rather than establish the chassis’s rated capability.

## Evidence and reproduction

`MPLCONFIGDIR=/tmp/crawler-mpl XDG_CACHE_HOME=/tmp/crawler-cache .venv/bin/python -m experiments.mechanics`

Model XML, 21 raw CSV files and summary JSON are in `results/mechanics/`. Tests cover the flat unpowered limit, forward motion, analytical mass/traction limits and stationary uphill initialization. Repeat with measured chassis mass, center of mass, wheel torque and suspension response before selecting hardware.

Sources: [MuJoCo Python API](https://mujoco.readthedocs.io/en/stable/python.html), [MJCF contacts and geometry](https://mujoco.readthedocs.io/en/stable/XMLreference.html), [Redcat candidate specification](https://www.redcatracing.com/products/redcat-ascent-18-crawler-1-18-rock-crawler).
