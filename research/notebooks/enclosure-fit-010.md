# EXP-010: electronics carriage and enclosure CAD fit

## Question
Can all candidate navigation electronics fit a declared custom carriage, and what payload mass and CG follow?

## Hypothesis
The 165 × 100 mm historical carrier should fail the 120 × 85 × 55 mm compact shell. A larger legacy envelope is a comparison only. The 125 × 90 × 70 mm two-level candidate may satisfy represented hard geometry; every keepout failure and unknown gate remains independent. Model hard clearance is 2 mm. Actual stock-box fit remains indeterminate.

## Inputs and assumptions
Authoritative inputs: configs/packaging/{parts-envelopes.json,sources.json,cad-protocol.json}. Manufacturer exterior vehicle dimensions are 218 × 130 × 114 mm; internal stock volume, roof geometry, track, mass and owned vehicle revision are unknown. Use proxy module envelopes, separate service/RF cable keepouts, a 75 g antenna including 3 m coax once, 252 g nonprinted allowances and exact native printed volume × PETG density 1.27 g/cm³. No added battery/solar panel. Dimensions mm; mass g; CG mm.

## Procedure
Commit all paths listed in cad-protocol.json before execution. From lab root run `.tools/cad-venv/bin/python -m experiments.packaging_cad results/packaging`. Pin build123d 0.13.0 and cadquery-ocp-novtk 8.0.1.1.0. Execute all three cases. Export closed native STEP solids/assembly, printable-part-only STL, GLB, mesh JSON and dimension SVG; verify bounding extents and mm-to-m axis conversion. Report all component pair clearances, shell/tray containment, ports and service/RF keepouts. Compute native plastic COM and weighted component CG, then emit payload-for-physics.json with separate AABB center and COM.

## Observations and raw results
Not executed. No native project geometry or fit pass is claimed. After committing exports, capture an actual viewer screenshot and attach raw mesh/report/STEP evidence.

## Failures and exclusions
Preserve all three cases. Unknown mass on legacy comparison is excluded explicitly, not assigned a measured zero. A hard-box pass never overrides a failed service/RF gate or an unknown vehicle-clearance gate.

## Interpretation
No results yet. This is a carriage concept and mass allocation study; a full installation pass must remain false until physical interfaces and constraints are known.

## Limitations
No measured vehicle shell, roof mount, steering/suspension/body-hinge sweep, actual connector/cable bend radii, all-direction RF approval, strength, waterproofing or thermal test. Proxy boxes are not supplier-detailed CAD; safety-board size is a conceptual allocation, not a routed design.

## Next steps
Feed exact CAD payload mass/CG/AABB to EXP-011 without substituting a lighter antenna or shrinking the old carrier. Measure owned vehicle and use a physical mockup before a final print.
