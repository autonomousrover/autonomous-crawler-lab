# EXP-001: controller command freshness and stop-state replay

## Question
Does the archived controller command-state model inhibit startup, require neutral synchronization, expire stale requests and prevent automatic restart?

## Hypothesis
Before running this experiment: initial output is inhibited; arming needs 3000 ms of fresh neutral requests; a request age of 250 ms latches timeout; reconnect or physical-stop reclosure cannot resume motion without rearm. A software stop requests neutral but does not claim motor power removal.

## Inputs and assumptions
Use the unmodified archived command model, fixtures/controller/SOURCE.json and configs/controller_protocol.json. Time is synthetic monotonic milliseconds at 50 ms ticks. Packet calls do not model Wi-Fi transport or authentication. Pulse values are illustrative requests, not measured ESC endpoints.

## Procedure
Run `node experiments/controller_protocol.mjs --output results/controller_protocol` from the lab root. Capture the Node version, source hashes and base Git commit. Preserve all eight scenarios and every recorded output row.

## Observations and raw results
Executed with Node 26.13.1 from preregistration/source commit c17bbfbe4dd4fd5e4045e8684c29ce6ef279fb0c. All eight cases met their acceptance checks; 466 raw output rows are preserved in events.csv. First arming occurred at 3000 ms, no-packet timeout at 3250 ms (250 ms after the last fresh request), and receive-first after a long gap remained latched in timeout. Reclosing the modeled physical stop left permit false. Software stop retained permit with a 1500 microsecond neutral request.

## Failures and exclusions
Eight required cases: startup, neutral synchronization, throttle/release, link loss, receive-first after a stale gap, physical stop/reclosure, software stop, and invalid/duplicate traffic. Exclude none. A failed assertion is an experimental result to investigate, not a reason to remove a scenario.

## Interpretation
Acceptance concerns this educational software state model only. It cannot establish a flashed ESP32 controller, authenticated radio link, electrical interlock, actual brake, or stopping distance.

## Limitations
No RF, circuit, actuator, scheduling-jitter or physical-vehicle model. The archived source cannot establish that a GPIO can switch Pi supply current or that a cloud response arrives on time.

## Next steps
Review the traces, then study Pi lifecycle and direct GNSS integration before camera/offload choices and interface-layout integration.
