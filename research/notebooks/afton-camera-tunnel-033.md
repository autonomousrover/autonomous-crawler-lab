# Afton camera image preparation and georeferenced tunnel

## Question
Can source images be replayed along their measured route with declared downsampling and viewpoint limitations?

## Hypothesis
Every source photo can be transformed into declared processing presets without implying a new camera viewpoint. Acceptance:122frames in each preset; source IDs/hash mapping preserved; dimensions and aspect ratio exact; synchronized viewer exposes the original capture and variants.

## Inputs and assumptions
Original photos are4:3 perspective source-camera views. Processing presets are1024×768RGB,640×480RGB and320×240grayscale. They are not exact Raspberry Pi sensor modes or calibrated emulation of Camera Module3 optics. The user requests an always-awake Raspberry Pi, ideal GNSS/GLONASS route position, perfect connectivity/cloud availability and ideal power. No telemetry, wake/sleep scheduling or ML navigation evaluation is performed. Source photo GPS is not thereby made accurate.

## Procedure
Pillow13.0.0 applies Lanczos resizing and JPEG quality87; gray320 additionally converts to grayscale. The prepare_photos producer is shared with030 and its exact manifest; this stage analyzes those processing outputs, not a second acquisition. scripts/render_afton_camera.py creates the comparison figure from actual frame62. The browser synchronizes capture IDs/timestamps across all three variants. Optional mission image billboards are anchored to sourceGPS at an assumed display height1.1m and retain explicit display-only labeling.

## Observations and raw results
All366 derivatives have source-frame mappings and verified file hashes. Each set contains122frames with dimensions1024×768,640×480or320×240. The same source-frame comparison is inspectable in the camera viewer and comparison figure; original-width photographs remain local.

[Preset manifest](../../results/afton/photos.json), [processing hashes](../../results/afton/phase030-manifest.json), [comparison figure](../../results/afton/camera-comparison.png), [figure execution](../../results/afton/camera-figure-manifest.json), [attribution](../../results/afton/ATTRIBUTION.md).

## Failures and exclusions
No viewpoint lowering, hidden-surface inference, fabricated frames or learned enhancement is performed. Motion blur and occlusion remain. A4:3 resize cannot match the physical field of view of our16:9nominal rover camera.

## Interpretation
These presets can support future image-size/cadence experiments. They preserve the photographed perspective. The georeferenced photo corridor supplies route context; the actual rover camera view is rendered from terrain geometry in034.

## Limitations
Cropping/resizing does not change height, parallax or visibility around obstacles. The optional billboard height is an illustration assumption, not a recovered camera pose. No perception or ML success is tested.

## Next steps
View the full rover and modeled lens along the DEM route in034, then use later calibrated imagery if actual camera performance is to be evaluated.
