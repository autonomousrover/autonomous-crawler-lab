# V1 solar, battery, switched compute and deadlines

## Question
What do assumed load, sunlight, reserve, Pi transitions and CPU schedules imply about mission endurance?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Finite battery reserve and transition overhead constrain useful compute duty; physical power-switch faults need explicit detection.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.energy_compute --output results/energy_compute; .venv/bin/python -m pytest tests/test_energy_compute.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Preserved 45 PV points, 28 battery cases, eight Pi-cycle cases, seven supervisor scenarios, four CPU workloads and two offload cases.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/2246336bd93e7b0ac60c47d7d0b83aba60bcb342/notes/energy-compute.md)

## Failures and exclusions
Retain reserve/unserved-load traces, boot/shutdown timeout, stale heartbeat, stuck switch and missed CPU deadlines. These failures constrain interpretation.

## Interpretation
Preserved 45 PV points, 28 battery cases, eight Pi-cycle cases, seven supervisor scenarios, four CPU workloads and two offload cases.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Synthetic irradiance and assumed load/capacity; no real panel, battery, Pi, ESP32 or switch was measured. Supervisor and energy policy are separate models.

## Next steps
Measure pack usable capacity, current profiles, compute boot/shutdown energy and route irradiance.
