# Daily energy with the compact active GPS antenna

## Question
How does the candidate active antenna current change the prior solar duty-cycle sensitivity?

## Hypothesis
The preregistered source and criteria are frozen at 0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c in configs/solar/revision-energy-protocol.json. Execution is evidence about the stated model, not a physical validation.

## Inputs and assumptions
The [151-row inventory](../../configs/solar/revision-inventory.csv) distinguishes row-total allocations from manufacturer specifications. Battery/payload are counted once; the provisional 600 g glider is separate and is not an OEM measured mass. Native panel solids are retained; most electronics, connectors and antenna geometry are dimensional proxies. The [primary source bundle](../sources/solar-revision-2026-12-02/findings.md) records exact documents, hashes and the antenna-feed caveat. The inherited finite battery is 5.55 Wh. Nominal additional antenna load is 0.066 W while GNSS is on, with 0.033/0.100 W sensitivities. Coordinated night sleep assumes GNSS VCC off. OEM-unknown charging is inhibited in baseline controls; 0.15/0.375 A charge caps, sunlight and load duty are hypotheses. Motion power remains uncoupled from CAD mass.

## Procedure
Producing source: 0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c. The [unchanged execution manifest](../../results/solar-revised-energy/manifest.json) records exact versions, input/output hashes and invocation. Working directory: the FAST lab checkout on macOS 26.6.2 arm64. Reproduce only into a new result directory after preregistration:

    /private/tmp/crawler-execution-venv/bin/python experiments/solar_revision_energy.py --registered-commit 0968301dc845d7f25a7bc9d1ba5c6fefe4f0826c --output results/solar-revised-energy

Later actual browser captures have their own source/time/tool metadata in [capture provenance](../../results/visual-captures-solar-revision-20261202/energy-capture.json); they do not replace producing versions.

## Observations and raw results
All 139 daily cases are retained: 25 complete the modeled schedule and 114 retain unmet demand. The 127 nominal +0.066 W cases have 17 completions and 110 failures; eight complete without battery depletion, including duplicate comparison identities. Each six-case +0.033/+0.100 W sensitivity set has four completions. The worst ledger residual is 8.6331e-13 Wh; all 400,320 raw rows passed storage/conservation checks.

![Actual result figure](../../results/solar-revised-energy/energy-comparison.png)

![Actual later browser screenshot](../../results/visual-captures-solar-revision-20261202/daily-energy.jpg)

## Failures and exclusions
No recorded cases were excluded. All shortfalls or failed criteria, raw traces/native exports and original manifests remain available. Later review and capture artifacts are separate from the execution record.

## Interpretation
Results support only the declared uncalibrated model. Completed schedules or modeled passes do not establish indefinite autonomy, physical charging, a load rating, a working camera or an installed vehicle.

## Limitations
Actual chassis mass/geometry, traction, torque, mounts, thermal behavior, EMC, sealing, cable fatigue, optics, hinge release and branch impact remain unmeasured. GPS coverage is L1-only for the selected stalk. The SparkFun 33 ohm feed resistor gives about 2.21 V at the antenna’s typical 30 mA assumption; gain/current at that bias are unknown. Candidate charging, protection and compute-reserve circuits require qualified component limits and bench testing. No build, charging or physical vehicle acceptance is claimed.

## Next steps
Use the later integrated decision [stage 030](solar-routed-feasibility-030.md). Qualify the battery/power path, weigh and measure the actual rover, and preregister bench/field work before hardware acceptance.
