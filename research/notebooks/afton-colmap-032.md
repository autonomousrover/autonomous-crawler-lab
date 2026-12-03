# Afton multiview reconstruction attempt

## Question
Can the overlapping trail images yield a metric-aligned COLMAP reconstruction with inspectable coverage and residuals?

## Hypothesis
The image overlap may support routewide multiview reconstruction. Acceptance for routewide use: at least80% of122source photos registered in one connected component with inspectable reprojection and metric alignment. Smaller components remain valid diagnostic outputs but do not satisfy routewide surface reconstruction.

## Inputs and assumptions
122 original-width perspective photos3264×2448 have unknown calibrated capture height and substantial blur. API camera parameters initialize a shared RADIAL camera as an explicit hypothesis. CPU-only pycolmap4.2.1 is installed in an isolated environment; no learned matcher or neural model is used.

## Procedure
Run scripts, exact options/defaults, dependency freeze and actual console logs are retained under results/afton/colmap. Trial01 uses1600px CPU SIFT and sequential matching. Trial02 fixes metadata intrinsics and lowers initialization triangulation angle to2degrees. Trial03 tests2000px and more features. Native binary/text models, camera matrices, colored PLY and browser previews are exported for each successful fragment. See RESULTS.md for exact command sequence and raw database retention.

## Observations and raw results
Trial01 produced no sparse model. Trial02 produced two disconnected components:5registered images/156points and4registered images/78points, totaling9/122images and234points. Mean reprojection errors1.1524px and1.1245px. Both binary models were reloaded and exports checked. Only7.38% ofsource images registered, far below the routewide criterion.

[Summary](../../results/afton/colmap/summary.json), [actual results and failures](../../results/afton/colmap/RESULTS.md), [component0 PLY](../../results/afton/colmap/components/0/points3D.ply), [component1 PLY](../../results/afton/colmap/components/1/points3D.ply), [options](../../results/afton/colmap/trial-02/options.json), [runtime capability](../../results/afton/colmap/runtime-capabilities.json).

## Failures and exclusions
Trial03 terminated with exit137 during matching; cause was not verified. Failed initialization, missing-parent undistortion retry and installation sandbox failure are retained in logs. Dense PatchMatch requiresCUDA in this installed wheel; has_cudaFalse, so no dense or watertight surface was produced. Large raw databases and original-width photos remain local.

## Interpretation
The routewide reconstruction hypothesis failed under these recorded trials. The two fragments are useful inspectable source-camera geometry, with arbitrary scale/orientation/origin. They are displayed separately rather than silently merged or presented as the terrain used by the rover.

## Limitations
Low reprojection error within small fragments does not establish metric accuracy, full-route coverage, a rover-height view or collision geometry. No dense surface, metric alignment or ground-truth camera height is claimed. The DEM is a different source and is never labeled COLMAP reconstruction.

## Next steps
Prepare honest source-viewpoint camera presets and a photo corridor; use the independently sourced DEM for broad-terrain rover visualization.
