# EXP-007: integrated power, wake and sensor wiring workbench

## Question
Can the selected controller, GNSS, capture node and external compute switch be connected without conflicting voltage domains, pins or off-domain paths?

## Hypothesis
A versioned net map plus sequencing/circuit checks can expose conflicts before a breadboard or PCB is assembled.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
Produce native schematic, pin/net map, annotated breadboard view and matching tool/version manifest. Check current-carrying paths separately from GPIO signals, off-domain buffering, reset defaults and supply ramp/discharge assumptions; report every ERC/DRC and circuit-model limitation.
Planned tools: KiCad, ngspice, generated SVG/net tables. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: normal domains, Pi off with GPIO attached, USB/debug cable attached, ESP32 reset, switch stuck on/off, GNSS/camera peaks, physical stop, pin-map conflict. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Choose the next schematic/protection revision and a bounded bench protocol. A connectivity or DRC pass is not physical qualification.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Choose the next schematic/protection revision and a bounded bench protocol. A connectivity or DRC pass is not physical qualification.
