# EXP-004: Pi camera versus ESP32 camera capture

## Question
Which camera capture path provides usable, timestamped rover images with an acceptable resource and energy budget?

## Hypothesis
Pi CSI capture and a separate ESP32-S3 camera node can supply comparable test images, but cold-start time, PSRAM, pin use, compression and radio load can change the useful capture cadence.

## Inputs and assumptions
Inputs are the linked prior experiment records and manufacturer references. Tool and board/camera/OS versions will be pinned for this run, not inherited from today's machine. Separate measured inputs, specifications and assumptions. Owner: experiment_recorder, with evidence review before advancing.

## Procedure
Version the same scene/image set and image sizes, record capture age and JPEG settings, account for memory/pins and boot/capture energy, and retain failed/blurred/missing frames. Do not infer capture power or image quality from processor labels.
Planned tools: rpicam-apps/Picamera2, esp32-camera, OpenCV, captured images and timing model. Preserve configuration, seeds, timestamps, raw outputs and the source/environment manifest.

## Observations and raw results
Planned; not executed. No physical or numerical outcome is claimed for this new experiment.

## Failures and exclusions
Required cases: Pi CSI/rpicam capture, separate ESP32 camera capture, camera sharing the primary MCU resource budget, cold start, low light, large JPEG, missing frame, radio busy. Retain all cases and explain every exclusion; a tool limitation is recorded as a limitation rather than a passed experiment.

## Interpretation
Select an actual sensor/board and determine whether a separate camera node is justified; a bare controller board is not assumed to include a camera.

## Limitations
This protocol does not establish measured device power, Wi-Fi coverage, GNSS accuracy, camera suitability or physical stopping. Applicable tools and real hardware must be verified separately.

## Next steps
Select an actual sensor/board and determine whether a separate camera node is justified; a bare controller board is not assumed to include a camera.
