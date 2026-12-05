# Open-source rover breadboard layout and electrical checks — run-03

## Question
Can the entire rover be reviewed in an editable breadboard layout with off-board power boundaries and bounded fault/rail simulations?

## Hypothesis
Retrospective attempt record, inherited from the preregistered parent stage. No individual preregistration is implied.

## Inputs and assumptions
Producing source `fac6e8d7125a22ae36805157ea8675569f0d293c`; exact input hashes and original execution timestamps remain in the raw manifest/logs under `results/rover-breadboard/run-03`. Desktop evidence only. No purchased, fabricated, energized or weighed vehicle. JP201 open: selected Gens guide excludes unattended installed charging. Prior mission mass/energy traces are unchanged; payload, motor heating, real stop, power-board layout/stability and whole-board energy remain unqualified.

## Procedure
See the exact argv, tool versions, source snapshots and commands in this attempt's retained files. This registration does not execute new physics or alter historical versions.

## Observations and raw results
Accepted current attempt; Editable native fixture passes graph/export checks; 33 actual ngspice and 22 lifecycle cases retain reserve, rail and readiness failures. Fresh/aged 6.03W loaded cutoff at 8.005/4.795s precedes 9.9405s timeout. No physical acceptance.

## Failures and exclusions
The parent notebook `research/notebooks/rover-breadboard-045.md` records the reviewed failure/correction sequence. Earlier artifacts are preserved and are not final candidate claims.

## Interpretation
This node distinguishes a full run from the stage summary and from later reruns. Native CAD or bounded simulation is distinct from hardware acceptance.

## Limitations
Desktop evidence only. No purchased, fabricated, energized or weighed vehicle. JP201 open: selected Gens guide excludes unattended installed charging. Prior mission mass/energy traces are unchanged; payload, motor heating, real stop, power-board layout/stability and whole-board energy remain unqualified.

## Next steps
Qualify supported pack/charging, actual power/reserve/shutdown, motor payload/thermal/stop and physical fit before autonomous use.
