# V1 mechanics, traction and payload sensitivity

## Question
How do grade, friction, roots and raised payload affect the assumed mini-crawler?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Reduced traction causes rollback; a raised center of mass increases side-slope overturning sensitivity.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.mechanics; .venv/bin/python -m pytest tests/test_mechanics.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Preserved 21 rigid-body cases: negative climb distances and high-tilt outcomes remain evidence, not successful vehicle trials.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/2246336bd93e7b0ac60c47d7d0b83aba60bcb342/notes/mechanics.md)

## Failures and exclusions
Keep all rollback cases, including grade_30_mu_0.35, and both high-payload tilt >65 degree cases. Earlier settling artifact and its regression are described in the original note.

## Interpretation
Preserved 21 rigid-body cases: negative climb distances and high-tilt outcomes remain evidence, not successful vehicle trials.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Uncalibrated rigid cylinders, independent slide-spring suspension and assumed mass/torque; no soil deformation or stock steering model.

## Next steps
Measure chassis geometry, mass, center of mass, suspension response and wheel torque before calibration.
