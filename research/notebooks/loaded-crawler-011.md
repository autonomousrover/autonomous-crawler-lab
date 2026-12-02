# EXP-011: CAD-derived payload mobility sensitivity

## Question
How does the CAD-derived payload change modeled motion across uncertain base mass, terrain and friction?

## Hypothesis
Added mass and raised/offset CG can worsen grade, root and side-slope performance. Execute the entire frozen stratified matrix, preserving rollback and persistent inversion. Positive signed progress is an observation, not a mission pass. No useful-progress or braking threshold will be invented after results.

## Inputs and assumptions
Authoritative matrix: configs/packaging/physics-protocol.json; dynamic handoff results/packaging/payload-for-physics.json. Base mass 0.35/0.60/0.84 kg; keep old 0.24 kg wheels/suspension and positive remaining chassis mass. Added payload aliases: unladen, historical 0.2 kg, exact CAD nominal/conservative, overload 0.65/0.8 kg. Distinct weighted COM and full AABB center are supplied in chassis-relative metres. No random inputs; no vehicle calibration.

## Procedure
Commit source/protocol before execution. From lab root run `/private/tmp/crawler-execution-venv/bin/python -m experiments.loaded_crawler --payload-path results/packaging/payload-for-physics.json --output-dir results/loaded-crawler`. MuJoCo 4.0.1, 2 ms implicitfast, Newton solver 100 iterations/tolerance 1e-8, 4 s drive plus 2 s zero-torque coast. Expected 336 cases before mass dedup: 216 grade, 54 mirrored cross-slope/high-CG, 24 XY offset, 36 roots and 6 reverse. Preserve per-case XML and every 2 ms CSV. Check analytic mass/CG, positive inertia, mirror symmetry, normal load and zero-drive limits before interpretation. Poster is preselected conservative CAD 20° grade, not outcome-selected.

## Observations and raw results
Not executed. Record source commit, exact engine/Python/NumPy/Matplotlib versions, raw input/output hashes, every outcome, plots and recorded preview. Commit raw preview before actual browser capture; later screenshots are not additional physics runs.

## Failures and exclusions
No unfavorable cases excluded. Outcome precedence: invalid execution, sustained inversion (body up dot world up ≤ 0 for at least 0.5 s), rollback/reverse (command-end signed uphill progress ≤ 0), positive progress. Historical peak tilt >65° remains a separate proxy. Zero-torque coast is not a brake test.

## Interpretation
No model result yet. The study can expose payload sensitivity under declared assumptions; it cannot establish that a real crawler will carry the package.

## Limitations
Generic rigid tires and suspension/contact/torque values are uncalibrated. Homogeneous cuboid inertia and full assembly AABB collision are conservative proxies. Unknown real CG/track/mass, soil, gearing, braking, roof structure, body and wire clearances require measurements.

## Next steps
Compare retained failures and input sensitivities, then register physical mass/CG, loaded slope, stop and articulation bench measurements before any real-vehicle capability claim.
