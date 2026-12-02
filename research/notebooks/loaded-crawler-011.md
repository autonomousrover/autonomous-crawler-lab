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
Executed all 336 cases with the original EXP-010 payload: 234 positive command-progress outcomes, 57 sustained inversions and 45 rollback/reverse outcomes. No execution errors. The highlighted 20° case gained 0.759 m during drive but ended the zero-torque coast at −3.835 m net progress and 4.250 m/s. This does not establish controlled stopping or real carrying capability. The later CAD revision was not rerun.

[Complete immutable raw result directory](https://github.com/pwdel/autonomous-crawler-lab/tree/0baa98518161f6707ed986f97c7d5c18bcfbc362/results/loaded-crawler). Figure and actual screenshot metadata accompany this stage; capture is a later inspection, not a rerun.

## Failures and exclusions
All57sustained-inversion and45rollback/reverse outcomes retained. Reverse-command cases belong to the rollback_or_reverse category and are not automatically failed drive tests. Positive progress is not a useful-distance acceptance threshold. No physical load/braking validation.

## Interpretation
The completed model matrix exposes adverse cases. The study can expose payload sensitivity under declared assumptions; it cannot establish that a real crawler will carry the package.

## Limitations
Generic rigid tires and suspension/contact/torque values are uncalibrated. Homogeneous cuboid inertia and full assembly AABB collision are conservative proxies. Unknown real CG/track/mass, soil, gearing, braking, roof structure, body and wire clearances require measurements.

## Next steps
Compare retained failures and input sensitivities, then register physical mass/CG, loaded slope, stop and articulation bench measurements before any real-vehicle capability claim.
