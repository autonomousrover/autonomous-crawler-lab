# Controller-centered rover interface baseline

## Question
Which component owns actuation, position and optional perception/power requests when adapting an existing rover?

## Hypothesis
An always-on ESP32-S3 can own the local control/freshness contract and GNSS acquisition; optional Pi/camera/server processing supplies observations or bounded requests. Hardware compatibility remains an assumption to verify.

## Inputs and assumptions
Use the archived controller model and SOURCE.json, existing rover/ESC/ESP32 manufacturer references and the earlier power-interface proposal. The owned rover and exact electronics revision remain unconfirmed. No camera is assumed to be fitted to the current board.

## Procedure
Preserve the original controller design entry, register a separate host command-state experiment, and fan out into power lifecycle, direct GNSS wiring, capture options, processing tradeoffs, fresh-observation integration and a power/interface workbench.

## Observations and raw results
The original controller design exists in the documentation repository; this entry establishes a research interface baseline, not a new hardware result. See fixtures/controller/SOURCE.json for the pinned original model and its hash.

## Failures and exclusions
No physical test or full-board emulation is claimed. Existing rollback, stop and power-domain gaps are retained as constraints on the new program.

## Interpretation
The ESP32 is the local actuator owner. A switched Pi is an optional perception computer; a server can process images but still needs a bounded observation interface. Direct GNSS-to-ESP32 communication does not require an additional controller.

## Limitations
No board has been fabricated, flashed or electrically validated by this baseline. Candidate ESC endpoints, camera selection, RF behavior and exact power-switch/latch circuitry need their own evidence.

## Next steps
Execute EXP-001, review its traces, then take EXP-002 Pi lifecycle and EXP-003 direct-GNSS workbench in the registered dependency order.
