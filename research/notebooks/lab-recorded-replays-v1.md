# V1 verified mechanics and navigation replay exports

## Question
Can the browser consume exported states without inventing unrecorded physics or hiding failed cases?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Case-complete exports can reproduce every recorded sample while retaining timing offsets and physical interpretation boundaries.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.export_visuals; .venv/bin/python -m pytest tests/test_visual_exports.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Exported all 21 mechanics and eight navigation cases; exact sample comparisons use the recorded 1e-9 tolerance.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/6a97f54a7a46265694e853783da1cd68aaa76269/notes/visual-replays.md)

## Failures and exclusions
Rollback and high-tilt cases remain selectable. Export fidelity errors stop generation rather than relaxing the tolerance.

## Interpretation
Exported all 21 mechanics and eight navigation cases; exact sample comparisons use the recorded 1e-9 tolerance.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Browser interpolation does not rerun physics; native pose-time offsets remain. Navigation wheel/contact dynamics were not recorded.

## Next steps
Keep source/output hashes and case coverage synchronized when deliberately producing a new replay stage.
