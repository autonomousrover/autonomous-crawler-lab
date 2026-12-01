# EXP-008: controller-centered integration decision

## Question
Which tested interfaces and remaining measurements support a first integrated rover bench build?

## Hypothesis
The controller, lifecycle, location, perception and power-layout evidence can support one bounded integration decision while preserving unresolved assumptions.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
Trace every accepted interface to an experiment and manual, list exact selected revisions, resolve pin/power conflicts, and define the next bench measurements with quantitative limits. Preserve alternatives and failed cases; no autonomous ground trial is implied.
Planned tools: research registry/evidence audit. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: local perception alternative, offboard alternative, hybrid alternative, missing evidence, conflicting revisions. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Issue an evidence-linked provisional integration choice and a new physical-bench experiment ID, or record why the decision remains unresolved.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Issue an evidence-linked provisional integration choice and a new physical-bench experiment ID, or record why the decision remains unresolved.
