# Read-only Afton replay review

Reviewed `experiments/afton_mission.py`, `experiments/afton_replay.py`, `web/afton/mission.html`, `web/afton/mission.js`, `web/afton/mission.css`, `tests/test_afton_mission.py` and actual `results/afton/{mission,terrain-mesh,photos}.json` in `/private/tmp/crawler-network-qa/autonomous-crawler-lab`.

## Finding and resolution

One small viewpoint fidelity issue was found: the renderer originally added 2 mm along the optical direction after loading the recorded lens center. Root fixed this in `f1566ad`: the rendered lens now uses the exact recorded position, and the camera-body/lens proxy meshes are on a third-person-only layer to avoid self occlusion. No other material bug was found in the reviewed current scenario. No repository files were changed by this review.

## Checks performed

Command: `/private/tmp/crawler-execution-venv/bin/python -m pytest tests/test_afton_mission.py -q -p no:cacheprovider` — **5 passed**.

Numerical inspection of all 751 exported states confirmed:

- Body bases are right handed and orthonormal: maximum RᵀR error 6.66e-16; minimum determinant 0.9999999999999993.
- Camera location equals body position plus body rotation times the native CAD lens offset `[0.0065,0,0.228]` m, maximum error 3.55e-15 m.
- Every timestamp equals route station / 0.15 m/s exactly at serialized precision.
- Source photo indices are monotonic, start at 0 and end at 121. All 122 source frames are available; mission progress selects 110 distinct nearest frames because source positions contain repeated/backtracking projected stations. Maximum jump is 3 frames. Source capture times stay monotonic.
- Native compressed payload SHA-256 is exactly `244837c9b9d911e899bd126ce8b63edf7c9bc7975f66238a662d678c074eca1c`, matching the mission metadata and current `revision-P126-camera100-upright/assembly-meshes.json.gz`.
- DEM WKT explicitly declares NAD83(2011) / UTM zone 15N + NAVD88 height, consistent with EPSG:6344 + EPSG:5703. Raster affine is `[517950,0.5,0,4965500,0,-0.5]`.
- Exported terrain uses pixel centers, east/north/Z-up metres and the same origin as the trajectory. The terrain grid is 400×151 cells, 0.5 m resolution. Negative grid Y spacing and triangle winding are consistent with an upward visible terrain surface.
- Current cropped height range is −5.2506 to 36.9453 m relative to origin, with no nodata spikes. The source nodata sentinel is −999999; trajectory sampling rejects it.

## Scope and assumptions verified

Native CAD coordinates are +X forward, +Y left, +Z up, mm, with assumed chassis origin `[95,65,-28]` mm. Camera CAD center `[101.5,65,200]` mm therefore yields the exact declared local offset. The chassis center is 55 mm above the modeled local ground tangent plane; the flat lens height is 283 mm. Ground-frame construction aligns forward with the centerline tangent projected into the DEM gradient plane, and sets the body up vector to the terrain normal. This is a broad-terrain kinematic orientation, not four-wheel contact integration.

The renderer contains the complete current 45-part native payload plus the existing generic chassis and four cylinder wheels. Wheel spin is explicitly kinematic. The nominal 75° diagonal / 16:9 camera view is an assumed manufacturer-level optics reference and is labeled uncalibrated. Lens view excludes route/photo overlays through separate layers. Original source photographs remain separately labeled and are not presented as recovered rover-height images. Optional image billboards disclose their assumed 1.1 m height and lack of calibrated poses.

The ideal mission assumptions match the requested limited scope: Pi continuously awake, ideal GNSS/GLONASS route position, full connectivity/cloud availability and ideal energy. The route is prescribed at 0.15 m/s; no ML/controller inference, duty cycling, power-budget result, traction, obstacle avoidance or dynamic steering capability is claimed. The 0.5 m bare-earth DEM does not resolve roots/vegetation or wheel-scale contact. Source-photo GPS uncertainty and its offset from the DNR centerline remain explicit.

No CUA/browser calls were made; another agent owned actual UI captures. Renderer visual success is therefore outside this read-only code/numeric review and should be confirmed from those captures.
