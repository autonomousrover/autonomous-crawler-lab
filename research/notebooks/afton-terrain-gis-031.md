# Afton DNR trail and half-metre lidar terrain alignment

## Question
What measured terrain elevations and grades underlie the actual photographed route, and how well does it align with the official DNR trail?

## Hypothesis
The DNR trail centerline and official0.5m bare-earth DEM can provide a reproducible broad-terrain profile near the photographed corridor. Acceptance: official source/datum retained; no nodata on selected route; all122 photo offsets reported; actual QGIS project reopens with every layer valid; grades have an explicit spatial baseline.

## Inputs and assumptions
The DEM is Float32 EPSG6344 NAD83(2011)/UTM15N metres with NAVD88 EPSG5703 height, project Geoid18. Local flight swath date2022-05-14; photography2022-09-07. Cell size0.5m, not a statement of point accuracy or wheel-scale geometry. The project reports10cm RMSEz class, not a per-cell forest guarantee. The official DNR State Park Trails Roads feature17431 is used between nearest endpoint projections.

## Procedure
Actual PyQGIS4.2.3 and GDAL3.13.3 ran outside the Git checkout. Exact build_gis.py/finalize_layout.py source bytes, native commands, metadata and asset hashes are retained. Open results/afton/terrain/afton_terrain.qgz with adjacent GeoPackage, raster and figures; all relative dependencies must be kept together. The local QGIS launcher and original execution-location caveat are in asset_manifest.json. Profile stations0.5m apart use bilinear DEM sampling; grade is a central5m window shortened at route ends. Cross sections sample plus/minus10m at quarter stations.

## Observations and raw results
Official centerline section187.500m, NAVD88 elevation218.052→251.981m, net ascent33.929m. Mean grade18.095%;5m-window grades7.648–29.105%. Median original photo GPS offset2.752m, maximum8.643m. The raw GPS polyline is231.906m; a7-frame moving-mean sensitivity path is193.341m. The copied QGIS project reopened with9/9 layers valid and all9sources inside the copied directory.

[QGIS project](../../results/afton/terrain/afton_terrain.qgz), [terrain/profile handoff](../../results/afton/terrain/terrain_pipeline.json), [analysis summary](../../results/afton/terrain/analysis_summary.json), [raw DEM](../../results/afton/terrain/afton_dem_05m_cogclip.tif), [DNR map](../../results/afton/terrain/afton_summer_map.pdf), [source and file hashes](../../results/afton/terrain/asset_manifest.json).

## Failures and exclusions
The raw image GPS zigzags and offsets are retained instead of claiming they are exact trail measurements. Current DNR line geometry has no supplied acquisition date; the summer PDF has a different publication history. Statewide metadata includes historical wording inconsistent with the project-specific newer datum description; the COG WKT and local project metadata govern this subset.

## Interpretation
This is a measured broad-terrain context suitable for a declared centerline visualization. DNR snapping is a modeling choice, not a correction validated against surveyed image camera positions.

## Limitations
Raster interpolation cannot recover roots, foliage or reliable wheel contact. The DEM and imagery are four months apart. Photo GPS displacement can put a sample on a bank, materially changing slope. DNR route width attributes are not measured trail clearance.

## Next steps
Attempt multiview image reconstruction in stage032; keep independently sourced terrain separate from image-derived geometry.
