# EXP-003: direct ESP32 GNSS UART and breadboard workbench

## Question
Can the existing primary ESP32 acquire timestamped GNSS fixes without a second controller or a running Pi?

## Hypothesis
A compatible 3.3 V breakout can feed the primary ESP32 UART while actuation timing remains bounded; stale or invalid fixes cannot authorize navigation.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
Pin-map/net checks show no supply short or GPIO conflict; replay rejects invalid checksums, no-fix records and stale timestamps; a missing receiver leaves actuator permission inhibited in autonomous mode. Pin the freshness budget before execution and report all units/coordinate frames.
Planned tools: Python serial/NMEA replay, KiCad/net-map checks, generated breadboard SVG, ngspice for supply coupling. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: valid fix, no fix, bad checksum, stale fix, UART unplugged, receiver restart, shared-rail disturbance, PPS present without usable position. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Document a primary-ESP32 workbench with GNSS TX to GPIO4 RX, optional GPIO5 TX to GNSS RX, optional GPIO6 PPS and common reference. Verify exact board revision, 3.3 V supply and default receiver configuration before physical wiring.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Document a primary-ESP32 workbench with GNSS TX to GPIO4 RX, optional GPIO5 TX to GNSS RX, optional GPIO6 PPS and common reference. Verify exact board revision, 3.3 V supply and default receiver configuration before physical wiring.
