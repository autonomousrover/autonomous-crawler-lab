# Afton photographed route and licensed image collection

## Question
Can all photos between the supplied Mapillary endpoints be retrieved as a continuous georeferenced route with attribution?

## Hypothesis
All API-listed photographs between the requested endpoint identities can be recovered in capture order. Acceptance: both endpoints in one sequence; every inclusive listed ID present once; dimensions and SHA256 verified; capture gaps quantified, all frames retained and per-image attribution recorded.

## Inputs and assumptions
The Mapillary viewport coordinates supplied by the user are not the photograph positions. Actual endpoint photo coordinates are44.841883333333,-92.769605555556 and44.841508333333,-92.771855555556. The sequence is tWm0ZwyPSlXBLbkE5RgHFq. Source camera height and accuracy are unknown; hip-height is a user observation, not a calibrated value.

## Procedure
Acquisition used the official Mapillary Graph endpoints with the default token intentionally documented by the official public demo. No user credential is embedded. Original-width renditions and metadata were acquired outside the Git checkout, with exact hashes/provenance preserved in inputs/afton and the local-only archive. Reproduce downloads with MAPILLARY_ACCESS_TOKEN and optionally AFTON_SOURCE_DIR, then run python inputs/afton/download-selected.py. Prepare public outputs using python -m experiments.afton_mission --photo-source SOURCE --output results/afton in the recorded Python3.11.15 environment. Producing preparation source: a43825bb9fdfc564a80534a1121e5443e56c636f.

## Observations and raw results
122/122 consecutive source photographs were acquired at3264×2448. The121 intervals are all exactly2s, spanning242s on2022-09-07. All122 original-width image hashes and366 prepared variant hashes were verified. The EPSG6344 projected raw photo polyline is231.906m; endpoint chord182.637m; largest raw GPS step6.270m. The original-width corpus totals111,502,774bytes. The original archive remains local at the user's request; no public original-photo archive is uploaded. Public renditions are attributed derivatives.

[Photo manifest](../../results/afton/photos.json), [ordered GPX](../../results/afton/route.gpx), [GeoJSON](../../results/afton/route.geojson), [execution/hashes](../../results/afton/phase030-manifest.json), [all attribution](../../results/afton/ATTRIBUTION.md).

## Failures and exclusions
No selected frame was dropped or synthesized. Some photos are heavily blurred, tilted or partly finger-occluded. The sequence response includes500 IDs with both endpoints inside its returned range;122 is the selected interval, not a claim to contain the whole sequence.

## Interpretation
The requested image corridor is reproducible as a source-camera replay. Mapillary image identity and actual metadata, rather than viewport centers, define its geographic evidence.

## Limitations
Image GPS accuracy and source camera height/pitch are uncalibrated. Mapillary original-width renditions are not the uploader's raw camera files. These are2022 observations, not a current field survey or a rover-height recording.

## Next steps
Use actual photo positions to compare official DNR trail geometry and measured broad terrain in stage031.
