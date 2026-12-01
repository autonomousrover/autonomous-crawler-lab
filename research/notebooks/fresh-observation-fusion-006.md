# EXP-006: fresh position and perception at the local controller

## Question
Can local control reject stale/conflicting GNSS and camera/server observations while preserving its actuator deadlines?

## Hypothesis
Explicit capture/fix times, coordinate frames and sequence IDs let the local supervisor distinguish useful observations from delayed requests without delegating raw actuator authority.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
Reject stale/future/replayed observations under a declared clock-error budget; preserve command freshness on camera/server loss; log every stop and recovery transition. Report coordinate-frame conversion tests and separate position uncertainty from heading.
Planned tools: Python/Node event replay, optional ROS 2 message interfaces after the simple contract is tested. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: fresh matching observations, camera stale, GNSS stale, server reconnect, clock skew, frame mismatch, contradictory observations, manual takeover. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Specify the observation/control interface and failure behavior before integrating navigation algorithms.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Specify the observation/control interface and failure behavior before integrating navigation algorithms.
