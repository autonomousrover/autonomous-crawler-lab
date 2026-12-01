# Recorded 3D simulation replays

Status: exported and checked against existing experiment evidence, 2026-12-01. These files support interactive visualization of the numerical experiments. They are not new contact simulations in the browser, measurements of a physical vehicle, or a validated crawler digital twin.

## What is exported

`results/visuals/manifest.json` uses schema version 1 and lists all **21 original mechanics cases** and **eight single-seed navigation cases**. Its relative `file` links lead to self-contained JSON scene records. Mechanics groups are Climb, Root and Cross-slope; failures such as rollback and high world tilt remain in the set.

The exporter imports the existing mechanics model and reproduces its 2 ms control and integration loop. For every case it compares all **200 original CSV rows**, including chassis position, tilt, average wheel angular velocity and shaft power, and checks the final summary's distance, lateral displacement, peak tilt, mass and analytical traction diagnostic. Export stops with a fidelity error if any absolute discrepancy exceeds `1e-9`; finite-state and tilt-threshold flags must also agree. Current exports reproduce the source exactly on the recorded MuJoCo 4.0.1 environment. They do not replace the original CSVs or summaries.

Each mechanics frame contains the native **world position and orientation of every visual/collision geometry**: ground plane, chassis box, payload box, four cylinders and, for root cases, the obstacle box. Native half-sizes and RGBA colors are retained. Quaternion components are explicitly `x, y, z, w`, converted from each geometry's MuJoCo world rotation matrix with `mju_mat2Quat`. Cylinders use their native local Z axis; a viewer must not impose another axle rotation after applying their quaternion.

The four suspension carrier bodies have inertial properties and slide joints but no native geometry. Their motion is visible through the wheel world transforms. The exporter does not invent struts, tire tread or stock live axles. Native wheel rotation is recorded; a viewer may add a contrasting orientation mark as an explanatory overlay, but it must follow the recorded wheel transform. A native plane is infinite for collision detection even though its size specifies a finite rendering extent. The browser may use a grid for context, without treating its visible edge as a simulated cliff.

## Timestamp fidelity

Mechanics frames retain the original CSV sample labels `0.002, 0.022, …, 3.982` seconds, plus an initial `0` and final `4` second frame: **202 frames per case**, with nominal 50 Hz interior sampling. The original loop calls `mj_step` and then reads body/geometry transforms without a post-step `mj_forward`. Those transforms correspond to the start of the integration step while `data.time` has advanced by 2 ms. `pose_time_s` records this distinction: final label `4` has native pose time `3.998`. Wheel velocity and shaft power remain the original post-step values. The initial frame uses `mj_forward` at the unloaded, stationary contact configuration.

Do not silently add `mj_forward` after stepping: it would produce a different pose than the original logged evidence. A viewer can use the preserved `t` labels for four-second playback and interpolate for display. Playback interpolation does not add validated states or support sub-step timing analysis.

Navigation copies all **2,000 rows per trace** without rerunning or smoothing the experiment. Its labels range from `0` to `39.98` seconds. The original loop updates position before logging under a step-start label, so its first row already includes a 20 ms motion update. The exporter retains that convention, adds no fictitious resting pose, and describes the offset in source metadata.

## Navigation rendering limits

The navigation replays contain recorded `x`, `y`, yaw, steering angle, vertical curve residual, GNSS fix age and commanded speed. The planned sinusoidal route is included in the same coordinates. The display vehicle uses assumed 155 mm wheelbase, 30 mm tire radius and 110 mm track for explanatory rendering only; the 2D bicycle experiment did not record wheel rotation, chassis height/pitch/roll, suspension or tire contacts. Do not present estimated wheel roll or contact motion as recorded physics.

This model assumes ideal heading and between-fix odometry, illustrative per-coordinate Gaussian GNSS noise, instantaneous commanded stopping and automatic numerical recovery. Its vertical curve residual is not perpendicular distance to the route. The browser must not imply that GNSS accuracy, obstacle avoidance, stopping distance or safe recovery has been established. Refer to [mechanics assumptions](mechanics.md) and [drive/navigation assumptions](drive-navigation.md).

## Provenance and reproduction

Each replay retains the SHA-256 hashes and lab-relative paths of its original CSV, summary and experiment source. Mechanics also retains its generated model XML hash and the MuJoCo version. The manifest records the exporter hash and lab Git commit at export. Per-file hashes identify the actual inputs; a commit ID alone does not identify uncommitted files. Full-precision JSON numbers are retained, and nonfinite JSON values are rejected.

From the lab root:

```sh
.venv/bin/python -m pytest tests/test_visual_exports.py tests/test_mechanics.py tests/test_drive_navigation.py -q
.venv/bin/python -m experiments.export_visuals
```

The first command checks case coverage, all mechanics CSV samples, summary fidelity, native geometry sizes/poses, quaternion order and normalization, moving wheels/suspension, exact navigation field copies, source hashes, and rejection of an altered trace. The second writes only `results/visuals/`. No experiment input or original result is changed. A source/model/environment mismatch is a reason to investigate or regenerate the original experiment deliberately, not to relax the export tolerance until publication succeeds.

The documentation site's gallery consumes these recorded files and supplies camera orbit, pause/play, speed and time controls. Static screenshots should identify their case and frame; they inherit the same model limitations and provenance as the replay.
