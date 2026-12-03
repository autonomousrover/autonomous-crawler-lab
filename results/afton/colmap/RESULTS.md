# Actual COLMAP result and retained failures

The CPU reconstruction recovered two disconnected sparse fragments from 9 of the 122 Afton source photographs (7.38%). Together they contain 234 sparse points. It did not reconstruct the full photographed route, a dense surface, or a rover collision mesh.

| Component | Source frame indices | Registered images | Sparse points | Observations | Mean reprojection error |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | 55,56,57,59,60 | 5 | 156 | 461 | 1.1524 px |
| 1 | 1,2,3,4 | 4 | 78 | 212 | 1.1245 px |

Best outputs are in `trial-02/sparse/0` and `trial-02/sparse/1`: native COLMAP binary/text models, colored `points3D.ply`, estimated `camera-poses.json`, `model-stats.json` and browser-friendly `sparse-preview.json`. They were reloaded successfully with pycolmap after export; see `trial-02/export-verification.log`. Each component has independent arbitrary orientation, origin and scale. Components were not merged or aligned to the DEM. Fixed intrinsics are the source API prior, not a newly measured calibration.

The two registered image groups were actually undistorted with COLMAP to a maximum dimension of 1024 pixels. `trial-02/undistorted/{0,1}` contains images and corresponding undistorted sparse models. This is a source-camera image operation, not synthetic rover imagery or depth reconstruction. The initial missing-parent-directory call failed and is preserved in `undistort-failed-missing-parent.log`; the corrected call succeeded in `undistort.log`.

`trial-02/sparse-fragments.svg` and `.png` plot the actual two point clouds, camera centers and registration coverage. These are result figures, not screenshots of a 3D application. Parent publication still needs its own actual screen capture.

## Trials and exact reproduction

Environment: Python 3.11.15, pycolmap 4.2.1, NumPy 2.4.6, Pillow 13.0.0, CPU only (`has_cuda=False`). No machine learning model was used.

1. Trial 01 (`run_colmap.py`): 1600 px SIFT extraction completed in 41.20 s, sequential matching in 63.22 s, mapper in 2.73 s. All 122 images produced 1,215,334 keypoints. Of 727 candidate pairs, 40 had verified geometry and 51 images were connected. Default initialization/refinement produced zero sparse models; native rejection logs are preserved.
2. Trial 02 (`retry_mapping.py`): copied the completed first database and ran a diagnostic fixed-intrinsics mapper with 2° initial triangulation angle, lower inlier limits and minimum model size 3. Completed in 3.02 s, producing the fragments above. Lower angle weakens depth conditioning and is explicitly recorded in the options.
3. Trial 03 (`run_colmap_2000.py`): 2000 px, 16,384 SIFT feature target, descriptor ratio 0.9, sequential overlap 12. Extraction completed in 68.87 s. The process terminated externally with exit 137 while matching image 2/122. Cause was not established; no completed match set or sparse model is claimed. The incomplete database, full native log, options and status at termination are preserved. Higher resource demand is a plausible explanation, not a measured cause.

Every script has a fixed trial directory and refuses to overwrite it. To rerun, set its RUN directory to a new empty trial name, preserving the original. The source collection remains `/private/tmp/afton-photo-source` with hashes, metadata, creator and licensing records.

```
/private/tmp/afton-colmap-venv/bin/python -u /private/tmp/afton-colmap-source/run_colmap.py
/private/tmp/afton-colmap-venv/bin/python -u /private/tmp/afton-colmap-source/retry_mapping.py
/private/tmp/afton-colmap-venv/bin/python -u /private/tmp/afton-colmap-source/run_colmap_2000.py
/private/tmp/afton-colmap-venv/bin/python /private/tmp/afton-colmap-source/export_preview.py trial-02
/private/tmp/afton-colmap-venv/bin/python -u /private/tmp/afton-colmap-source/undistort_sparse.py
```

Initial install failed inside the network sandbox, then the authorized escalated install succeeded; both logs remain. No COLMAP native CLI was present, so the isolated Python wheel supplied the actual native COLMAP implementation. Dense PatchMatch is explicitly CUDA-only in this wheel's API; it was not run.

Large intermediate databases remain in this temporary evidence directory (the complete directory is about 721 MB). Do not copy them blindly into Git. Publish the small native sparse outputs, scripts, exact options, all logs, result figures and manifests; either retain database hashes with their declared local availability or deliberately package the raw databases into an appropriate external archive. Input photograph hashes are already preserved in `trial-01/input-frames.json`.

## Model audit and GIS runtime

The separate `/private/tmp/afton-model-audit.md` identifies the current lab checkout, reused native rover assembly, exact camera/chassis transforms, generic base limitations, Three.js version and historical dynamics boundary. `qgis-smoke.py/log/qgz` prove the installed QGIS 4.2.3 bundled Python can write an actual headless project after the documented PYTHONPATH/PROJ_DATA bootstrap. Root owns the final route/terrain/virtual-camera pipeline. This work changed no repository files.
