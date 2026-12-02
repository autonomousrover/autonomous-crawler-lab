# EXP-013: apply service openings through completed support geometry

## Question
Can all candidate navigation electronics fit a declared custom carriage, and what payload mass and CG follow?

## Hypothesis
EXP-010 preserved the compact legacy failure and larger comparison. This follow-up tests only the defined opening relief. The 125 × 90 × 70 mm two-level candidate may satisfy represented hard geometry; every keepout failure and unknown gate remains independent. Model hard clearance is 2 mm. Actual stock-box fit remains indeterminate.

## Inputs and assumptions
Authoritative inputs: configs/packaging/{parts-envelopes.json,sources.json,cad-complete-opening-protocol.json}. Manufacturer exterior vehicle dimensions are 218 × 130 × 114 mm; internal stock volume, roof geometry, track, mass and owned vehicle revision are unknown. Use proxy module envelopes, separate service/RF cable keepouts, a 75 g antenna including 3 m coax once, 252 g nonprinted allowances and exact native printed volume × PETG density 1.27 g/cm³. No added battery/solar panel. Dimensions mm; mass g; CG mm.

## Procedure
Commit all paths listed in cad-protocol.json before execution. From lab root run `.tools/cad-venv/bin/python -c "from experiments.packaging_cad import run; from pathlib import Path; run(Path('results/packaging-complete-openings'), Path('configs/packaging/cad-complete-opening-protocol.json'))"`. Pin build123d 0.13.0 and cadquery-ocp-novtk 8.0.1.1.0. Execute only the declared service-v3 case with corrected operation order and unchanged v2 dimensions. The camera opening changes from minimum [122,6,26] / size [4,34,14] mm to [120,6,24] / [6,34,19] mm; no component/envelope/mass allowance changes. Export closed native STEP solids/assembly, printable-part-only STL, GLB, mesh JSON and dimension SVG; verify bounding extents and mm-to-m axis conversion. Report all component pair clearances, shell/tray containment, ports and service/RF keepouts. Compute native plastic COM and weighted component CG, then emit payload-for-physics.json with separate AABB center and COM.

## Observations and raw results
Executed the corrected native operation order. Allocated hard-part clearance and all represented service-zone checks passed. The modeled mass is 412.39846 g. Actual vehicle fit, all-direction antenna clearance, cable retention, mount strength and enclosed thermal behavior remain unverified.

[Complete immutable raw result directory](https://github.com/pwdel/autonomous-crawler-lab/tree/0baa98518161f6707ed986f97c7d5c18bcfbc362/results/packaging-complete-openings). Figure and actual screenshot metadata accompany this stage; capture is a later inspection, not a rerun.

## Failures and exclusions
All model failures retained. EXP-010 compact legacy carrier fails; original custom service zones fail. EXP-012 retains the same two service intersections. EXP-013 changes operation order after a synthetic regression showed that later-added support ledges filled the declared opening. Its represented hard/service geometry passes, while full RF, cable/structural/thermal and actual chassis gates remain unknown.

## Interpretation
The geometry results remain conditional. This is a carriage concept and mass allocation study; a full installation pass must remain false until physical interfaces and constraints are known.

## Limitations
No measured vehicle shell, roof mount, steering/suspension/body-hinge sweep, actual connector/cable bend radii, all-direction RF approval, strength, waterproofing or thermal test. Proxy boxes are not supplier-detailed CAD; safety-board size is a conceptual allocation, not a routed design.

## Next steps
Compare the new mass to the 413.1757 g original CAD payload. EXP-011 retains its exact original heavier payload input; do not relabel that run as a run of the revision. Measure owned vehicle and use a physical mockup before a final print.
