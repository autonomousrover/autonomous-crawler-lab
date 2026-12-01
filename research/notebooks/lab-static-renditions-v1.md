# V1 static simulation and CAD renditions

## Question
Can source-backed static views remain available when native/browser rendering is unavailable?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
Headless renditions can show the exact selected case/frame/CAD mesh while disclosing their rendering limits.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
.venv/bin/python -m experiments.render_visual_posters; .venv/bin/python pcb/render_pcb_3d.py
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Preserved three recorded-state posters and a native-board rendition with source hashes, camera choices and image hashes.

## Failures and exclusions
Native MuJoCo CGL attempt failed with invalid CoreGraphics connection; the documented headless Matplotlib fallback remains explicit.

## Interpretation
Preserved three recorded-state posters and a native-board rendition with source hashes, camera choices and image hashes.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
Scientific Matplotlib rendition, not a photograph or physically based renderer. Transparent-mask painter ordering has documented limitations.

## Next steps
Keep source case/frame, camera and renderer provenance attached to every published rendition.
