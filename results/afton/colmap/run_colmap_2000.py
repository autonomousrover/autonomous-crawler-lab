"""CPU-only SIFT/SfM of preserved Afton photographs; no machine learning.

Run with /private/tmp/afton-colmap-venv/bin/python -u run_colmap.py.
Output sparse models retain arbitrary SfM scale/orientation until separately aligned.
"""
from pathlib import Path
import json,sys,hashlib,datetime,time,platform,traceback
import numpy as np
import pycolmap as p
ROOT=Path('/private/tmp/afton-colmap-source')
SOURCE=Path('/private/tmp/afton-photo-source')
RUN=ROOT/'trial-03'
RUN.mkdir(exist_ok=False)
IMAGES=RUN/'ordered-images';IMAGES.mkdir()
manifest=json.loads((SOURCE/'manifest.json').read_text()); frames=manifest['frames']
rows=[]
for row in frames:
    name=f"{row['index']:04d}_{row['image_id']}.jpg"
    (IMAGES/name).symlink_to(SOURCE/row['original_path'])
    rows.append({'name':name,**row})
(RUN/'input-frames.json').write_text(json.dumps(rows,indent=2)+'\n')
reader=p.ImageReaderOptions();reader.camera_model='RADIAL'
focal=frames[0]['camera_parameters'][0]*3264
reader.camera_params=','.join(map(str,[focal,1632,1224,*frames[0]['camera_parameters'][1:]]))
extract=p.FeatureExtractionOptions();extract.max_image_size=2000;extract.num_threads=6;extract.use_gpu=False;extract.sift.max_num_features=16384
match=p.FeatureMatchingOptions();match.num_threads=6;match.use_gpu=False;match.guided_matching=True;match.sift.max_ratio=.9;match.sift.max_distance=.8
pairs=p.SequentialPairingOptions();pairs.overlap=12;pairs.quadratic_overlap=False;pairs.loop_detection=False;pairs.num_threads=6
mapping=p.IncrementalPipelineOptions();mapping.num_threads=6;mapping.random_seed=0;mapping.mapper.random_seed=0;mapping.triangulation.random_seed=0;mapping.ba_use_gpu=False;mapping.max_runtime_seconds=600;mapping.min_model_size=3;mapping.ba_refine_focal_length=False;mapping.ba_refine_extra_params=False;mapping.mapper.abs_pose_refine_focal_length=False;mapping.mapper.abs_pose_refine_extra_params=False;mapping.mapper.init_min_num_inliers=50;mapping.mapper.init_min_tri_angle=2;mapping.mapper.init_max_forward_motion=.99;mapping.mapper.abs_pose_min_num_inliers=20;mapping.mapper.abs_pose_min_inlier_ratio=.15;mapping.triangulation.min_angle=1;mapping.mapper.filter_min_tri_angle=1
options={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'python':sys.version,'platform':platform.platform(),'pycolmap':p.__version__,'numpy':np.__version__,'has_cuda':p.has_cuda,'device':'cpu','images':len(rows),'camera_mode':'SINGLE','camera_initialization_scope':'All122 source images same3264x2448 and same Mapillary perspective focal/k1/k2 metadata. RADIAL initialization uses normalized focal*max(width,height),principalpoint imagecenter; convention compatibility is an assumption and calibration is refined. No EXIF present. Shared camera within single source sequence.','reader':reader.todict(),'extraction':extract.todict(),'matching':match.todict(),'pairing':pairs.todict(),'mapping':mapping.todict()}
(RUN/'options.json').write_text(json.dumps(options,indent=2,default=str)+'\n')
state={'state':'running','stages':{}}
def save(): (RUN/'run-status.json').write_text(json.dumps(state,indent=2)+'\n')
def stage(name,fn):
    started=time.time();print('STAGE START',name,flush=True);save()
    try:r=fn()
    except BaseException as e:
        state['state']='failed';state['error']=repr(e);state['stages'][name]={'duration_s':time.time()-started,'failed':True};save();raise
    state['stages'][name]={'duration_s':time.time()-started,'failed':False};save();print('STAGE DONE',name,state['stages'][name],flush=True);return r
DB=RUN/'database.db'
stage('extract',lambda:p.extract_features(DB,IMAGES,image_names=[r['name'] for r in rows],camera_mode=p.CameraMode.SINGLE,reader_options=reader,extraction_options=extract,device=p.Device.cpu))
stage('sequential_match',lambda:p.match_sequential(DB,matching_options=match,pairing_options=pairs,device=p.Device.cpu))
models=stage('incremental_mapping',lambda:p.incremental_mapping(DB,IMAGES,RUN/'sparse',options=mapping))
results=[]
for ident,rec in models.items():
    out=RUN/'sparse'/str(ident);rec.write_text(out);rec.export_PLY(out/'points3D.ply')
    cameras=[]
    for image in rec.images.values():
        if not image.has_pose:continue
        pose=image.cam_from_world()
        cameras.append({'image_id':image.image_id,'name':image.name,'camera_id':image.camera_id,'center_sfm':image.projection_center().tolist(),'cam_from_world_matrix':pose.matrix().tolist(),'cam_from_world_quaternion_xyzw':pose.rotation.quat.tolist(),'cam_from_world_translation':pose.translation.tolist()})
    info={'model_id':ident,'num_reg_images':rec.num_reg_images(),'num_cameras':rec.num_cameras(),'num_points3D':rec.num_points3D(),'num_observations':rec.compute_num_observations(),'mean_track_length':rec.compute_mean_track_length(),'mean_reprojection_error_px':rec.compute_mean_reprojection_error(),'summary':rec.summary(),'coordinate_scope':'SfM reconstruction coordinates; arbitrary orientation,scale and origin,not DEM or rover-height coordinates.','cameras':[{'camera_id':c.camera_id,'model':c.model_name,'width':c.width,'height':c.height,'params':c.params.tolist()} for c in rec.cameras.values()]}
    (out/'camera-poses.json').write_text(json.dumps(cameras,indent=2)+'\n');(out/'model-stats.json').write_text(json.dumps(info,indent=2)+'\n');results.append(info)
    print('MODEL',json.dumps(info),flush=True)
state['state']='completed';state['models']=results;state['registered_images_unique']=len(set(c['name'] for r in models.values() for c in r.images.values() if c.has_pose));save()
print('RUN COMPLETE',json.dumps(state),flush=True)
