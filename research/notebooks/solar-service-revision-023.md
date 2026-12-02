# Correct panel orientation, routed leads and elevated camera assembly

## Question
Can upward-facing panels, coiled connected PV leads, a compact sky-view antenna and a folding central camera mast be packaged without wheel interference?

## Hypothesis
The preregistered source and criteria are frozen at 267ba028da29f0b46a4f6fbdc74f2adc47352d5a in configs/solar/revision-cad-protocol.json. Execution is evidence about the stated model, not a physical validation.

## Inputs and assumptions
The [151-row inventory](../../configs/solar/revision-inventory.csv) distinguishes row-total allocations from manufacturer specifications. Battery/payload are counted once; the provisional 600 g glider is separate and is not an OEM measured mass. Native panel solids are retained; most electronics, connectors and antenna geometry are dimensional proxies. The [primary source bundle](../sources/solar-revision-2026-12-02/findings.md) records exact documents, hashes and the antenna-feed caveat.

## Procedure
Producing source: 267ba028da29f0b46a4f6fbdc74f2adc47352d5a. The [unchanged execution manifest](../../results/solar-service-revision/run-manifest.json) records exact versions, input/output hashes and invocation. Working directory: the FAST lab checkout on macOS 26.6.2 arm64. Reproduce only into a new result directory after preregistration:

    /private/tmp/solar-cad-venv/bin/python -m experiments.solar_revision results/solar-service-revision

Later actual browser captures have their own source/time/tool metadata in [capture provenance](../../results/visual-captures-solar-revision-20261202/retained-capture.json); they do not replace producing versions.

## Observations and raw results
All six cases failed the represented hard-envelope gate: 12 retained component-pair failures per P126 pose and 11 per P105 pose. Native FPC/base/mast, PV/tray/support and coax/bracket intersections were independently confirmed. All represented keepout checks passed. P126 100 mm/folded payload was 801.953166 g nominal; P105 was 915.211919 g. This negative revision remains evidence for the later passage repair.

![Actual result figure](../../results/solar-service-revision/revision-P126-camera100-upright/dimensions-top.svg)

![Actual later browser screenshot](../../results/visual-captures-solar-revision-20261202/retained-cad-023.jpg)

## Failures and exclusions
All six fit failures and original native reports remain immutable. The historical viewer and its dependencies are pinned to cd66ba550a02d31703a8947cefb9b8f8503d8df4; current defaults display the separate repaired revision.

## Interpretation
Results support only the declared uncalibrated model. Completed schedules or modeled passes do not establish indefinite autonomy, physical charging, a load rating, a working camera or an installed vehicle.

## Limitations
Actual chassis mass/geometry, traction, torque, mounts, thermal behavior, EMC, sealing, cable fatigue, optics, hinge release and branch impact remain unmeasured. GPS coverage is L1-only for the selected stalk. The SparkFun 33 ohm feed resistor gives about 2.21 V at the antenna’s typical 30 mA assumption; gain/current at that bias are unknown. Candidate charging, protection and compute-reserve circuits require qualified component limits and bench testing. No build, charging or physical vehicle acceptance is claimed.

## Next steps
Use the later integrated decision [stage 030](solar-routed-feasibility-030.md). Qualify the battery/power path, weigh and measure the actual rover, and preregister bench/field work before hardware acceptance.
