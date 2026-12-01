# V1 electrical rail, inrush and interlock simulations

## Question
How do assumed supply impedance, inrush and protection/interlock logic affect the modeled rails?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Separating logic and compute supplies and controlling inrush reduces modeled disturbance, subject to unvalidated component/plant assumptions.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.electrical; .venv/bin/python -m pytest tests/test_electrical.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Eight real ngspice transient runs and their console logs are preserved; generic circuits are not vendor-model or physical validation.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/a66a13d70cffb086154cdf66b55ad77e7207804f/notes/electrical-pcb.md)

## Failures and exclusions
Retain shared-rail droop, fast-inrush disturbances, undervoltage and watchdog/interlock fault cases. No failed trace is omitted.

## Interpretation
Eight real ngspice transient runs and their console logs are preserved; generic circuits are not vendor-model or physical validation.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Assumed circuit models; no fabricated regulators, independent stop module, power latch or signal-isolation path has been validated.

## Next steps
Bench-measure startup/stall/radio transients and validate independent interlocks on the actual components.
