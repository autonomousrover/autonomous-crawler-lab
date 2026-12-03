# User-directed first virtual mission

Origin: current Codex conversation, thread 01a233ac-f6f0-75f1-935d-8eadbaa5a88f, 2026-12-02 America/Chicago. This is a structured preservation of the request, not an independently observed field survey.

Start Mapillary image: https://www.mapillary.com/app/?pKey=395156489439573
End Mapillary image: https://www.mapillary.com/app/?pKey=158824346750002

Collect all intervening photos and derive the actual GPS trail in southern Afton State Park, Minnesota. Use the Mapillary API and QGIS. Acquire the official DNR park/trail map and Minnesota 0.5-metre lidar-derived terrain to estimate measured incline. Attempt COLMAP reconstruction from the actual images. Prepare downsampled imagery and a georeferenced tunnel; visualize the current complete rover moving over terrain with a third-person 3D view and its camera view.

Assume Raspberry Pi continuously awake, ideal GNSS/GLONASS location and full cloud connectivity. Assume ideal power regardless of driving or Pi use. Exclude telemetry design, wake/sleep scheduling and ML navigation model evaluation from this mission. Use the existing research skills and agents to register separate phases, publish evidence and feature them on the homepage as phases progress.

The user estimates a downward-looking camera near hip height; this remains an observation to assess, not calibrated camera extrinsics. Map viewport coordinates must not replace actual photo metadata.
