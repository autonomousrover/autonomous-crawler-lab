# V1 preliminary connector carrier layout

## Question
Can the proposed external module interfaces be represented in a routed, inspectable carrier?

## Hypothesis
Retrospective reconstruction from the original committed research, not a preregistration:
A connector-only carrier can document interface allocation while active power and stop functions remain external.

## Inputs and assumptions
All original source/configuration and raw files are registered below at immutable Git snapshots.
Read the original note and input manifest for units, seeds and assumed plant parameters.
Manufacturer specifications and candidates are not measurements of the actual vehicle.

## Procedure
From the lab root, with the matching recorded environment:
```sh
KICAD_CONFIG_HOME=/private/tmp/crawler-kicad-config .tools/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 pcb/build_carrier.py
.venv/bin/python pcb/connectivity_visual.py
.venv/bin/python pcb/render_carrier.py
.tools/KiCad.app/Contents/MacOS/kicad-cli pcb drc -o pcb/drc-report.txt pcb/crawler-carrier.kicad_pcb
```
The import verified artifacts against Git objects. It did not rerun or overwrite the original results.

## Observations and raw results
Preserved native KiCad board, nine footprints, 23 nets, routed copper, net/pin map, DRC and STEP evidence. This is preliminary CAD.

[Full original experimental report](https://github.com/pwdel/autonomous-crawler-lab/blob/a66a13d70cffb086154cdf66b55ad77e7207804f/notes/electrical-pcb.md)

## Failures and exclusions
Keep console warnings and DRC report. GPIO38 was reserved and SCL moved to GPIO41 due to the selected DevKitC-1 v1.1 LED conflict.

## Interpretation
Preserved native KiCad board, nine footprints, 23 nets, routed copper, net/pin map, DRC and STEP evidence. This is preliminary CAD.
This supports only the stated model, file-integrity or CAD conclusion; no physical validation is inferred.

## Limitations
No assembled modules; no fabricated board; routing/DRC does not establish electrical safety, footprint compatibility or manufacturability.

## Next steps
Verify actual board revisions, connector pin maps and external watchdog/latch/isolation implementation before fabrication.
