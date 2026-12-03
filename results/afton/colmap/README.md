# Afton CPU COLMAP attempt

Source:122 original Mapillary route photographs collected by root at `/private/tmp/afton-photo-source`; photographer allen,2022-09-07,CC-BY-SA4.0. Original images are3264×2448 and lack embeddedEXIF; API camera parameters/dimensions are preserved in source manifest. See original collection attribution/provenance. Source sequence tWm0ZwyPSlXBLbkE5RgHFq is contiguous every2s over242s and231.57m summedGPS track.

This directory is an actual CPU SIFT/incremental SfM run, not learned reconstruction. `run_colmap.py` creates deterministic chronological image names through symlinks to originals, uses source API camera metadata as an initial calibration hypothesis, refines the shared RADIAL camera and estimates sparse geometry/poses from image correspondences. Pixel observations and raw reconstruction coordinates retain their native scope. These are human-height/source-camera photographs, not rover-camera imagery.

## Environment and commands

```
/private/tmp/crawler-execution-venv/bin/python -m venv /private/tmp/afton-colmap-venv
/private/tmp/afton-colmap-venv/bin/python -m pip install pycolmap pillow
/private/tmp/afton-colmap-venv/bin/python -u /private/tmp/afton-colmap-source/run_colmap.py > /private/tmp/afton-colmap-source/trial-01.log 2>&1
```

Install froze pycolmap4.2.1,NumPy2.4.6,Pillow13.0.0,Python3.11.15 on arm64macOS. `requirements-frozen.txt` contains exact wheel packages. `install.log` retains initial sandboxDNS failure; `install-escalated.log` retains successful permitted installation. Script refuses an existing trial directory; adjust RUN to a fresh trial directory to reproduce without overwriting evidence.

Trial01 uses maximage1600,SIFT8192featuretarget,6CPUthreads,shared RADIALcamera initialized from consistent source metadata f=.694146527347*3264,cx1632,cy1224,k1−.062403390616,k2−.0603994499556. Exact normalization equivalence to physical camera is an assumption; final focal/distortion are fitted. Sequential matching is sorted by chronological prefix, overlap10 plusquadratic overlap, guidedmatching,no learnedmatcher. Incrementalmapper randomseed0 and900s budget. All actual options/defaults serialized in `trial-01/options.json`; full native logs `trial-01.log`; failure/status `trial-01/run-status.json`. Sparse reconstructions remain separate if disconnected; do not silently merge.

## Output interpretation

`trial-01/sparse/N` contains nativeCOLMAPbinary,textmodels,`points3D.ply`,`camera-poses.json`,`model-stats.json`. Exported camera matrices are cam_from_world; camera centers are in rawSfM coordinates. Points have color from source photos. Raw SfM scale/orientation/origin are arbitrary until separately aligned using stated priors; pointcloud is not ground-truth terrain or validated rovercollision geometry. Intrinsics are estimates, not a calibration of the rovercamera. Reconstruction success only means photometric/geometric correspondences supported a sparse model under those options. Registration losses and disconnected components remain in stats.

DensePatchMatch is unsupported by installed CPU-onlypycolmapwheel: has_cudaFalse and native patch_match_stereo API documents requiresCUDA. No dense or watertight surface is claimed. See runtime-capabilities.json.

## Separate QGIS runtime smoke test

`qgis-smoke.py/log/qgz` demonstrate actual headlessQGIS4.2.3 project writing from sourceDEM andGeoJSONtrack. These are temporary smoke artifacts; root owns final GIS pipeline. Exact working launcher:

```
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=/Applications/QGIS-final-4_2_3.app/Contents/Resources/python3.12:/Applications/QGIS-final-4_2_3.app/Contents/Resources/python3.12/lib-dynload:/Applications/QGIS-final-4_2_3.app/Contents/Resources/python3.12/site-packages \
PROJ_DATA=/Applications/QGIS-final-4_2_3.app/Contents/Resources/qgis/proj \
QT_QPA_PLATFORM=offscreen \
/Applications/QGIS-final-4_2_3.app/Contents/MacOS/python3.12 /private/tmp/afton-colmap-source/qgis-smoke.py
```
