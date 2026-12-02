# Full-load motion with routed solar cables and camera mast

## Question
How do six routed CAD variants perform across420 frozen full-load hill, obstacle, coast and cross-slope cases?

## Hypothesis
The preregistered source and criteria are frozen at 89ddf12f46a0d05b6c38e38ee10bd1313553050c in configs/solar/routed-dynamics-protocol.json. Execution is evidence about the stated model, not a physical validation.

## Inputs and assumptions
The [151-row inventory](../../configs/solar/revision-inventory.csv) distinguishes row-total allocations from manufacturer specifications. Battery/payload are counted once; the provisional 600 g glider is separate and is not an OEM measured mass. Native panel solids are retained; most electronics, connectors and antenna geometry are dimensional proxies. The [primary source bundle](../sources/solar-revision-2026-12-02/findings.md) records exact documents, hashes and the antenna-feed caveat. Six native CAD handoffs supply full mass/CG/tensor and separated collision boxes. Four seconds of velocity control are followed by two seconds of zero torque. Ground-XY drift and coast rollback are final-displacement metrics; only grade has unladen controls. There is no active brake or motor/battery electrical coupling.

## Procedure
Producing source: 89ddf12f46a0d05b6c38e38ee10bd1313553050c. The [unchanged execution manifest](../../results/solar-routed-dynamics/run-manifest.json) records exact versions, input/output hashes and invocation. Working directory: the FAST lab checkout on macOS 26.6.2 arm64. Reproduce only into a new result directory after preregistration:

    /private/tmp/crawler-execution-venv/bin/python -m experiments.solar_revision_dynamics --protocol configs/solar/routed-dynamics-protocol.json --execute results/solar-routed-dynamics

Later actual browser captures have their own source/time/tool metadata in [capture provenance](../../results/visual-captures-solar-revision-20261202/motion-capture.json); they do not replace producing versions.

## Observations and raw results
All 420 cases completed: 111 meet modeled criteria and 309 fail, with zero numerical execution errors and zero geometry-invalid cases. Passes by group are grade 39/156, obstacle 47/96, combined grade/obstacle 0/96 and cross-slope 25/72. All 427 output hashes, 339 committed inputs, 420 compressed/uncompressed trace hashes and 126,420 raw rows were independently audited. The minimum continuous-stroke wheel-clearance bound is 2.5 mm.

![Actual result figure](../../results/solar-routed-dynamics/revision-dynamics.svg)

![Actual later browser screenshot](../../results/visual-captures-solar-revision-20261202/routed-hill-20.jpg)

## Failures and exclusions
No recorded cases were excluded. All shortfalls or failed criteria, raw traces/native exports and original manifests remain available. Later review and capture artifacts are separate from the execution record.

## Interpretation
Results support only the declared uncalibrated model. Completed schedules or modeled passes do not establish indefinite autonomy, physical charging, a load rating, a working camera or an installed vehicle.

## Limitations
Actual chassis mass/geometry, traction, torque, mounts, thermal behavior, EMC, sealing, cable fatigue, optics, hinge release and branch impact remain unmeasured. GPS coverage is L1-only for the selected stalk. The SparkFun 33 ohm feed resistor gives about 2.21 V at the antenna’s typical 30 mA assumption; gain/current at that bias are unknown. Candidate charging, protection and compute-reserve circuits require qualified component limits and bench testing. No build, charging or physical vehicle acceptance is claimed.

## Next steps
Use the later integrated decision [stage 030](solar-routed-feasibility-030.md). Qualify the battery/power path, weigh and measure the actual rover, and preregister bench/field work before hardware acceptance.
