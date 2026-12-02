# Solar charging interlocks and computer shutdown reserve

## Question
Which source-loss, reset, cell and capacitor faults defeat charging or graceful computer shutdown?

## Hypothesis
Charge control fails closed on each unqualified guard. Nominal20F may hold6W for5s; conservative12.6F plus path resistance may fail, even when ideal energy seems sufficient. Long shutdown and unbuffered lifecycle faults expected to fail.

## Inputs and assumptions
Frozen protocol: `configs/solar/power-protocol.json`. Full component rows: `configs/solar/inventory.json` (row-total grams, base excludes battery). Sources: `research/sources/solar-2026-12-02/`.
Record input paths/hashes, random seeds, dataset revisions, hardware revision and environmental conditions.

## Procedure
Planned: record the exact reproduction command, working directory, operating system,
runtime/package versions, simulator, layout/CAD/3-D software and export versions.
Attach version-command output or the committed execution manifest as evidence.

## Observations and raw results
Not executed. Link raw data and figures with units, hashes, run IDs and timestamps when available.
Visual recorder: add a figure and a separate actual experiment/replay screenshot through
the visual-evidence skill. Record capture source commit/path, time and capture tool
separately from the original execution versions. Planned work shows diagrams only.

## Failures and exclusions
Not executed. Retain failed runs and explain every exclusion.

## Interpretation
No result claimed. Distinguish numerical/model findings from bench or field validation.

## Limitations
Planned: state uncertain parameters, unmodeled effects and what this stage cannot establish.

## Next steps
Specify the next experiment or decision and register its relationship to this stage.
