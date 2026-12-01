# EXP-002: scheduled and requested Pi power lifecycle

## Question
Can the always-on controller start a fully powered-off Pi on a schedule or request, then shut it down and remove power in the correct order?

## Hypothesis
The ESP32 can supervise an external switch/latch with separate application-ready, heartbeat and shutdown-complete signals; loss of heartbeat alone never establishes a clean shutdown.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
No normal supply cut before poweroff-complete; no camera result accepted before application-ready; at most three failed boot attempts; every forced cut is fault-labeled. Sweep capture periods of 5, 30 and 180 seconds with explicitly assumed boot/shutdown timing, then replace assumptions with measurements.
Planned tools: Python state model, existing supervisor traces, ngspice for selected supply/ramp question. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: scheduled wake, external request, boot never ready, shutdown never acknowledged, stale heartbeat, stuck-on supply switch, ESP32 reset while Pi runs, startup glitch on completion input. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Choose lifecycle signals, timing contract and the next focused power-circuit model; do not select a physical power module from a software-only pass.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Choose lifecycle signals, timing contract and the next focused power-circuit model; do not select a physical power module from a software-only pass.
