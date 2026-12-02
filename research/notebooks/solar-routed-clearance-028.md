# Routed solar cables and printed clearance repair

## Question
Do explicit printed passages and length-preserving cable routes resolve all six retained native clearance failures?

## Hypothesis
A disclosed engineering repair should remove the six known routing failures using bounded printed cuts and full cable lengths. All six cases were used in pre-freeze regression design; this is not blind validation.

## Inputs and assumptions
The [151-row inventory](../../configs/solar/revision-inventory.csv) distinguishes row-total allocations from manufacturer specifications. Battery/payload are counted once; the provisional 600 g glider is separate and is not an OEM measured mass. Native panel solids are retained; most electronics, connectors and antenna geometry are dimensional proxies. The [primary source bundle](../sources/solar-revision-2026-12-02/findings.md) records exact documents, hashes and the antenna-feed caveat.

## Procedure
Producing source: cd66ba550a02d31703a8947cefb9b8f8503d8df4. The [unchanged execution manifest](../../results/solar-routed-clearance/run-manifest.json) records exact versions, input/output hashes and invocation. Working directory: the FAST lab checkout on macOS 26.6.2 arm64. Reproduce only into a new result directory after preregistration:

    /private/tmp/solar-cad-venv/bin/python -m experiments.solar_revision_clearance results/solar-routed-clearance

Later actual browser captures have their own source/time/tool metadata in [capture provenance](../../results/visual-captures-solar-revision-20261202/routed-capture.json); they do not replace producing versions.

## Observations and raw results
All six cases pass the represented hard/keepout gates. Every one of 151 input rows and 22 native material parts is retained. Printed removal reduces P126 payload by 5.692477 g and P105 by 5.387677 g; nominal 100 mm/folded payloads are 796.260689 g and 909.824241 g. The 50 mm controls are 795.381043 g and 908.944596 g. All cable AABB candidates are checked; outside bounded terminal volumes, recorded overlap is zero.

![Actual result figure](../../results/solar-routed-clearance/revision-P126-camera100-upright/dimensions-top.svg)

![Actual later browser screenshot](../../results/visual-captures-solar-revision-20261202/routed-cad-P126.jpg)

## Failures and exclusions
No recorded cases were excluded. All shortfalls or failed criteria, raw traces/native exports and original manifests remain available. Later review and capture artifacts are separate from the execution record.

## Interpretation
The repair meets represented geometry checks only. Printed removal may weaken load paths; cable/connector geometry and bounded terminal regions remain allocated. The P126 service loop is about 0.413 turn, not a full coil.

## Limitations
Actual chassis mass/geometry, traction, torque, mounts, thermal behavior, EMC, sealing, cable fatigue, optics, hinge release and branch impact remain unmeasured. GPS coverage is L1-only for the selected stalk. The SparkFun 33 ohm feed resistor gives about 2.21 V at the antenna’s typical 30 mA assumption; gain/current at that bias are unknown. Candidate charging, protection and compute-reserve circuits require qualified component limits and bench testing. No build, charging or physical vehicle acceptance is claimed.

## Next steps
Use the later integrated decision [stage 030](solar-routed-feasibility-030.md). Qualify the battery/power path, weigh and measure the actual rover, and preregister bench/field work before hardware acceptance.
