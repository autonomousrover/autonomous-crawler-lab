# V1 drive control, navigation and command freshness

## Question
How do motor assumptions, GNSS noise, fix dropout and power removal affect the modeled crawler?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Idealized heading/odometry cannot remove GNSS error; removing drive energy need not stop downhill motion.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.drive_navigation; .venv/bin/python -m pytest tests/test_drive_navigation.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Seven drive traces, eight navigation traces, 60 seeded trials and watchdog bounds are retained, including low-traction and failed-stop outcomes.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/2246336bd93e7b0ac60c47d7d0b83aba60bcb342/notes/drive-navigation.md)

## Failures and exclusions
Retain negative low-traction speed, continued kill_downhill motion and all seeds. The old gearbox-loss solver failure is documented with its limiting-case regression.

## Interpretation
Seven drive traces, eight navigation traces, 60 seeded trials and watchdog bounds are retained, including low-traction and failed-stop outcomes.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Separate motor and bicycle models; ideal heading/odometry, instantaneous commanded stopping and illustrative per-axis GNSS noise. No firmware or measured radio link.

## Next steps
Bench-measure winding parameters, servo response, actual neutral/brake behavior and stop/rollback response.
