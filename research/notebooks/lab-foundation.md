# Reproducible lab foundation

## Question
How should reproducible engineering inputs, experiments, tests and evidence be separated?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
A versioned lab can preserve code, assumed inputs, tests and raw outcomes independently of the public website.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
git show a7e62c3:README.md
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Initialized the repository and reproducible-research plan. Runnable setup and executed evidence arrived in later commits; no physical capability was established.

## Failures and exclusions
No discarded experiment run is inferred from repository initialization.

## Interpretation
Initialized the repository and reproducible-research plan. Runnable setup and executed evidence arrived in later commits; no physical capability was established.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
This foundation is repository infrastructure, not an executed hardware test.

## Next steps
Read the executed suites before choosing the next physical measurement.
