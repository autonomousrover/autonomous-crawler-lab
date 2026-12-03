# Afton virtual mission implementation plan

> **For agentic workers:** Use the research-workflow coordinator and specialized source, visual and publication roles. One integration owner writes registry/site state.

**Goal:** Publish a reproducible real-photographed Afton trail mission with licensed images, official map and measured terrain, an honest COLMAP attempt, camera preparation and full-rover third-person/camera replay.

**Architecture:** Versioned source manifests feed five registered experiments. Geographical data uses actual image metadata; GIS terrain and image-derived geometry retain separate provenance. A synchronized browser viewer replays source photography and the rover camera/rendered terrain with evidence scope visible.

**Tech stack:** Mapillary Graph API, QGIS/GDAL, COLMAP, Python, existing native CAD and browser Three.js viewer; exact executing versions recorded per stage.

## Global constraints

- Continuously awake Pi, perfect GNSS/GLONASS and network, ideal power; no ML model, telemetry or wake-cycle evaluation.
- Original photos remain original; low rover viewpoint is rendered from 3D geometry, never claimed to be recovered by cropping.
- Preserve actual gaps, failed reconstruction trials, coordinate/datum uncertainty and image/terrain date differences.
- No invented route points masquerading as measurements; interpolation is labeled. Terrain raster resolution is not obstacle-scale truth or vertical accuracy.
- Immutable existing showcase editions; capture outgoing homepage before replacing features. Register every stage/page and exact tools/artifact hashes.

## Execution stages

- [ ] 030: Verify shared sequence, choose inclusive endpoint interval, acquire every usable full-resolution image, record metadata/hash/attribution and route GeoJSON/GPX. Verify endpoint identity, ordering, missing frames and geographic bounds.
- [ ] 031: Download official DNR map and 0.5m terrain subset, retain raw metadata/datum/units, build QGIS project and sample a terrain profile in metres. Verify transformation and sample/nodata handling; plot route/elevation/grade with limits.
- [ ] 032: Run actual COLMAP feature extraction/matching/mapping and, where feasible, dense reconstruction. Preserve command logs, versions and failures. Align supported geometry to metric route/terrain and quantify registration coverage/residuals. Do not call fallback DEM geometry COLMAP reconstruction.
- [ ] 033: Produce declared camera presets from actual images, perspective-aware transformations, georeferenced image tunnel and frame/pose manifest. Verify dimensions, source mapping and licensing. Camera height remains uncalibrated in source photos.
- [ ] 034: Reuse latest complete rover meshes/camera mount; derive time-indexed route and terrain-relative body/wheel orientation. Build third-person and onboard camera views, playback/seek and source-frame comparison. Label trajectory replay vs dynamics, support COLMAP/DEM layers with honest gaps.

## Verification and publication

- Meaningful geometry/unit/route and asset tests; no photograph fabrication. Pin software/source snapshots and raw evidence.
- Each completed stage needs a readable figure and actual inspected viewer screenshot with separate capture provenance.
- Commit clean lab; sync docs, classify new evidence, register routes, update toolbox Overview and actual usage. Run deterministic builders, research audit and applicable tests.
- Publish each reviewable phase, update homepage demonstrations in order, preserve outgoing editions, operate hosted viewers and verify source links/screenshots.
