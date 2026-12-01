# EXP-005: local, offboard and hybrid perception tradeoff

## Question
When is Pi-local perception, camera-to-server processing or a hybrid preferable after upload, wake and idle energy are included?

## Hypothesis
Offloading can reduce onboard compute demand only when capture/radio/retry energy and response age remain acceptable; intermittent links can make local processing or a stopped state preferable.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
Use identical versioned images and scoring; compare end-to-end observation age, deadline misses, joules per accepted frame, idle/boot/shutdown energy and outage response. Declare frame-age limits before execution. Return timestamped observations/requests to the local supervisor; reject stale responses.
Planned tools: Python event/energy model, OpenCV/ONNX Runtime or selected model runtime, optional ns-3 after simpler replay proves insufficient. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: Pi-local inference, ESP32-camera upload to user-owned server, hybrid local gate/server inference, bandwidth sweep, latency jitter, response reordering, outage, retries, cold Pi boot. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Choose a provisional processing policy from the measured/declared tradeoffs. No cloud account is provisioned and no paid inference is invoked by this plan.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Choose a provisional processing policy from the measured/declared tradeoffs. No cloud account is provisioned and no paid inference is invoked by this plan.
