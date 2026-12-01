# V1 native KiCad board GLB export

## Question
Can the actual routed bare-board geometry be exported as a self-contained, auditable GLB?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Native CAD export plus binary-geometry checks can establish file fidelity without inventing assembled components.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python pcb/export_glb.py; .venv/bin/python -m pytest tests/test_pcb_glb.py -q
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Preserved 3,197,876-byte GLB, 75,123 triangles and native 165 x 100 mm outline; no external buffers or assembled component meshes.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/6a97f54a7a46265694e853783da1cd68aaa76269/notes/pcb-3d.md)

## Failures and exclusions
Retain the macOS source-file-attributes warning despite exporter exit zero; independent binary/geometry checks establish file integrity.

## Interpretation
Preserved 3,197,876-byte GLB, 75,123 triangles and native 165 x 100 mm outline; no external buffers or assembled component meshes.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Bare connector carrier, not fabricated/assembled hardware. Geometry checks do not validate electronics.

## Next steps
Preserve the original native GLB when adding viewer batching or future assembled models.
