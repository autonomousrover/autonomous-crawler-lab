# Afton terrain traversal with full rover and camera views

## Question
Can the current full rover traverse the reconstructed route in a repeatable visualization with terrain orientation and synchronized third-person and camera views?

## Hypothesis
The current complete modeled rover can be visualized on the georeferenced broad-terrain route with synchronized body and exact camera transforms. Acceptance: finite right-handed orthonormal poses; lens offset matches CAD; timeline monotonic; first/last source frames reachable; terrain and full native mesh hashes verified; third-person/lens/play/seek views operate.

## Inputs and assumptions
The user requests an always-awake Raspberry Pi, ideal GNSS/GLONASS route position, perfect connectivity/cloud availability and ideal power. No telemetry, wake/sleep scheduling or ML navigation evaluation is performed. Source photo GPS is not thereby made accurate. The existing45-part P126100mmupright native payload is reused with generic chassis and cylinder wheels, not a scanned commercial chassis. CAD origin[95,65,-28]mm; lens offset[0.0065,0,0.228]m; chassis nominal normal offset55mm, giving flat lens height283mm. Nominal75degree diagonal FOV at16:9 references Camera Module3 Standard, not calibration.

## Procedure
python -m experiments.afton_replay --terrain results/afton/terrain --output results/afton generated751states from the DNR route. Path is resampled0.25m, prescribed speed0.15m/s. Ground-frame orientation uses local DEM gradients over2m, forward tangent over2m and orthonormal basis. Camera position/direction/up are exported from the exact CAD transform. Three.js0.187.0 replays poses; it never integrates traction or body dynamics. The viewer verifies the compressed native CAD SHA256 before display and omits sensor-envelope proxies from the lens rendering.

## Observations and raw results
751finite states cover187.482m of the resampled line in1249.879s at assumed0.15m/s, with33.929mnetascent. Forward pitch spans3.400–17.660degrees using the2m local orientation baseline, distinct from the031five-metre grade statistic. Independent numeric review found max RtransposeR error6.66e-16 and lens-transform error3.55e-15m. Source-frame mapping is monotonic0→121;110distinct nearest frames are selected along the ideal path while all122 remain available in source replay.

[Recorded poses and assumptions](../../results/afton/mission.json), [terrain mesh](../../results/afton/terrain-mesh.json), [profile/angle figure](../../results/afton/mission-profile.png), [independent numerical review](../evidence/afton-replay-review.md), [native CAD source](../../results/solar-routed-clearance/revision-P126-camera100-upright/payload-for-physics.json).

## Failures and exclusions
Initial review found a2mmrender-only lens offset; it was removed so the view uses the recorded lens center. The image-derived COLMAP fragments are not the terrain mesh. This ideal trajectory does not test whether real motors, tires or steering can realize the prescribed path.

## Interpretation
This meets the visualization scope: full current CAD payload, broad terrain orientation, third-person view, modeled lens view and separately labeled source imagery under the user's ideal assumptions. The original photographs are not presented as recovered rover-height images.

## Limitations
No traction, motor torque, braking, suspension articulation, collision avoidance, steering control, GNSS radio error, cloud latency, energy or ML evaluation is performed.0.5mterrain cannot resolve wheel-scale roots. Future dynamic navigation needs measured rover geometry, surface properties and a separate executed model.

## Next steps
Use this mission as a visual baseline; later add calibrated rover-height perception and dynamic path following as new stages, preserving these ideal assumptions.
