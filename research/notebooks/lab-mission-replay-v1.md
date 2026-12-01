# V1 connected motor-energy replay

## Question
How does feeding recorded motor-energy traces into the battery ledger change the modeled mission?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
A conserved ledger can connect recorded drive demand with compute duty and solar scenarios without claiming synchronized full-vehicle dynamics.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.mission; .venv/bin/python -m pytest tests/test_mission.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Preserved 12 motor-trace/Pi-duty/panel combinations with input trace hashes and conserved battery ledgers.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/2246336bd93e7b0ac60c47d7d0b83aba60bcb342/notes/mission.md)

## Failures and exclusions
Retain every scenario and reserve/exhaustion outcome; keep all source trace hashes and assumptions.

## Interpretation
Preserved 12 motor-trace/Pi-duty/panel combinations with input trace hashes and conserved battery ledgers.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Replay couples motor-energy demand to a separate ledger, not every mechanical, radio and perception subsystem in one digital twin.

## Next steps
Replace assumed plant parameters with bench measurements before extending model coupling.
