# Mapillary Afton trail acquisition

Acquired 2026-12-03 UTC (2026-12-02 America/Chicago) from public Mapillary Graph API and the image-CDN URLs it returned. No paid API or private/user credential was used. User explicitly authorized automated public-image acquisition and public research publication. Public API access used the default demo token deliberately published by Mapillary in its official `api-demo` project. Do not publish that token in research artifacts; scripts read the `MAPILLARY_ACCESS_TOKEN` environment variable. The saved official source is redacted. Original CDN URLs in raw metadata are signed, temporary transport locators, not durable image identities.

## Primary sources

- Official public demo source and README: https://github.com/mapillary/api-demo
- Official running demo: https://mapillary.github.io/api-demo/
- Official JavaScript saved locally as `official-demo-app.redacted.js`: https://raw.githubusercontent.com/mapillary/api-demo/main/app.js
- Official Graph API endpoint pattern: `https://graph.mapillary.com/{image_id}?fields=...`, Authorization OAuth using the official demo's documented default token.
- Sequence listing: `https://graph.mapillary.com/image_ids?sequence_id=tWm0ZwyPSlXBLbkE5RgHFq`
- Mapillary API reference (requires login when checked): https://www.mapillary.com/developer/api-documentation
- Official imagery license and attribution guidance: https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data
- The official guidance's license link resolves to CC BY-SA4.0: https://creativecommons.org/licenses/by-sa/4.0/
- Creator: [allen](https://www.mapillary.com/app/user/allen), Mapillary creator ID103216498583817.
- First selected image: https://www.mapillary.com/app/?pKey=395156489439573
- Last selected image: https://www.mapillary.com/app/?pKey=158824346750002

## Scope and continuity

Both user-selected images report sequence `tWm0ZwyPSlXBLbkE5RgHFq`. The public image_ids endpoint returned500 IDs and no paging object. Both requested endpoints lie inside that result, at zero-based indices178 and299. The inclusive contiguous slice has122 images. This acquisition does not claim to contain the entire sequence outside the requested endpoints. Every selected frame's metadata confirms the same sequence and creator. Every adjacent selected pair has exactly2000ms capture-time separation. No frame was interpolated or synthesized.

Endpoint GPS is taken from each image's metadata, not user-provided map viewport centers. First: longitude -92.769605555556, latitude44.841883333333. Last: longitude -92.771855555556, latitude44.841508333333.

## Files and reproducibility

- `sequence_ids.json`: unmodified Graph image_ids response.
- `selected_ids.json`: ordered inclusive122 image IDs.
- `metadata/{id}.json`: complete per-image Graph response including original and computed positions/orientations, capture timestamps, camera model, dimensions, creator, and signed download URLs.
- `images/{id}.jpg`: bytes downloaded directly from Graph `thumb_original_url` without local transformation. This is an original-width Mapillary rendition, not a claim to possess the uploader's raw file. All images3264x2448.
- `replay_images/{id}.jpg`: resized derivative, maximum dimension1024, JPEG quality75, generated using macOS sips.
- `manifest.json`, `manifest.csv`, `track.geojson`: ordered IDs, timestamps, reported GPS/camera fields, stable attribution URLs, file paths, measured dimensions and SHA256 hashes.
- `SHA256SUMS`: checksums for all original-width and replay images.
- `downloads.json`: acquisition result and original-width byte hashes.
- `summary.json`: count, time/continuity, GPS distances, image sizes, byte totals.
- `acquire.py`, `sequence.py`, `download_selected.py`, `prepare_manifest.py`: acquisition and derivative scripts. Set `MAPILLARY_ACCESS_TOKEN` in the execution environment using an authorized Mapillary token (the official demo documents its published default). Scripts never print that value. Commands: `python3 acquire.py`; `python3 sequence.py`; sequence.py selects the inclusive slice by endpoint identity; `python3 download_selected.py`; `python3 prepare_manifest.py`.

## Attribution for public use

For each displayed frame visibly link the corresponding image and creator and retain the license link. Example: [Afton State Park trail](https://www.mapillary.com/app/?pKey=395156489439573) by [allen](https://www.mapillary.com/app/user/allen), via [Mapillary](https://www.mapillary.com/), licensed [CC BY-SA4.0](https://creativecommons.org/licenses/by-sa/4.0/). Replay images have been resized and JPEG-recompressed. Preserve that modification notice. Adapted image material must retain the applicable ShareAlike terms. Metadata retains individual image URLs for per-frame attribution.

## Limits

GPS and Mapillary computed_rotation/camera fields are provider-reported metadata, not independently validated ground-truth camera poses. Original-width imagery has sufficient pixel dimensions to attempt photogrammetry, but heavy motion blur is visible in the first image and may impair matching; successful reconstruction must be measured separately. No claim that every frame is suitable for SfM is made by acquisition alone. GPS-derived distances are descriptive and may contain consumer GPS error. Mapillary API terms/reference pages displayed a login requirement when checked; public demo source and official help guidance were accessible.

## Source and acquisition timestamps

Official demo source commit: `bbf4f29395116b5c019af87bd3e5c836487cedda` (https://github.com/mapillary/api-demo/commit/bbf4f29395116b5c019af87bd3e5c836487cedda). `api-provenance.json` records the unredacted public-source SHA256, source commit metadata, and exact timestamp+selected headers of a successful Graph confirmation. The API URL is unversioned; no API version header was exposed in that response, so no specific version is invented. `metadata_retrieved_at_utc` records the local filesystem write-completion time of each metadata response (not a server-provided event). Capture timestamps are original provider fields and are distinct.

Camera reference documentation: https://mapillary.github.io/mapillary-js/api/interfaces/api.ImageEnt/ and https://mapillary.github.io/mapillary-js/docs/extension/procedural-data-provider/. `camera_parameters` for perspective is `[focal,k1,k2]`; `computed_rotation` is an angle-axis rotation vector, and MapillaryJS works in local ENU. These data are retained as provider priors, not treated as independently measured ground truth.

## Acquisition validation

Confirmed122 distinct original-width SHA256 hashes; all244 original-width and replay image hashes independently rechecked. All122 image responses confirm the same sequence ID and creator. All121 adjacent capture intervals are2000ms. Original files total111,502,774 bytes;1024x768 derivatives total26,794,946 bytes. Metadata response write-completion timestamps span2026-12-03T03:24:18.498013Z to2026-12-03T03:24:40.498045Z. GPS polyline length231.571m; GPS step median1.752m, maximum6.256m (not a ground-truth trail survey). Contact sheet inspection shows some stronger frames, some heavy motion blur, camera pitch/roll variation, and at least one finger-obscured frame; none were silently excluded.

## Repository reproduction adapter

The two captured acquisition scripts are adapted for repository-relative sibling loading. Set `MAPILLARY_ACCESS_TOKEN` and optionally `AFTON_SOURCE_DIR` (default `/private/tmp/afton-photo-source`), then run `python inputs/afton/download-selected.py`. The committed selected-image-ids.json pins the requested interval. API credentials are never embedded. Original-width photos and large COLMAP databases remain local at the user's request; only attributed experiment renditions and outputs are published.
