from pathlib import Path
import pycolmap as p,json,shutil,time,sys
ROOT=Path('/private/tmp/afton-colmap-source');RUN=ROOT/'trial-02';RUN.mkdir(exist_ok=False)
shutil.copyfile(ROOT/'trial-01/database.db',RUN/'database.db')
images=ROOT/'trial-01/ordered-images'
o=p.IncrementalPipelineOptions();o.num_threads=6;o.random_seed=0;o.mapper.random_seed=0;o.triangulation.random_seed=0;o.ba_use_gpu=False;o.max_runtime_seconds=600;o.min_model_size=3
o.ba_refine_focal_length=False;o.ba_refine_extra_params=False;o.mapper.abs_pose_refine_focal_length=False;o.mapper.abs_pose_refine_extra_params=False
o.mapper.init_min_num_inliers=50;o.mapper.init_min_tri_angle=2;o.mapper.init_max_forward_motion=.99;o.mapper.abs_pose_min_num_inliers=20;o.mapper.abs_pose_min_inlier_ratio=.15;o.triangulation.min_angle=1;o.mapper.filter_min_tri_angle=1
(RUN/'options.json').write_text(json.dumps({'source_database':'../trial-01/database.db','purpose':'Diagnostic sparse retry; initial tri-angle2deg (was16),fixed shared metadata intrinsics (was refined),min3image model (was10),inlier threshold50 (was100); preserved original attempt. Lower angle weakens depth conditioning; not terrain truth.','mapping':o.todict()},indent=2,default=str)+'\n')
t=time.time();models=p.incremental_mapping(RUN/'database.db',images,RUN/'sparse',options=o);info=[]
for ident,rec in models.items():
 out=RUN/'sparse'/str(ident);rec.write_text(out);rec.export_PLY(out/'points3D.ply');cameras=[]
 for image in rec.images.values():
  if not image.has_pose:continue
  pose=image.cam_from_world();cameras.append({'image_id':image.image_id,'name':image.name,'camera_id':image.camera_id,'center_sfm':image.projection_center().tolist(),'cam_from_world_matrix':pose.matrix().tolist(),'cam_from_world_quaternion_xyzw':pose.rotation.quat.tolist(),'cam_from_world_translation':pose.translation.tolist()})
 stats={'model_id':ident,'num_reg_images':rec.num_reg_images(),'num_cameras':rec.num_cameras(),'num_points3D':rec.num_points3D(),'num_observations':rec.compute_num_observations(),'mean_track_length':rec.compute_mean_track_length(),'mean_reprojection_error_px':rec.compute_mean_reprojection_error(),'summary':rec.summary(),'coordinate_scope':'RawSfM arbitrary similarity,not terrain or rovercamera truth','cameras':[{'camera_id':c.camera_id,'model':c.model_name,'width':c.width,'height':c.height,'params':c.params.tolist()}for c in rec.cameras.values()]}
 (out/'camera-poses.json').write_text(json.dumps(cameras,indent=2)+'\n');(out/'model-stats.json').write_text(json.dumps(stats,indent=2)+'\n');info.append(stats);print('MODEL',json.dumps(stats),flush=True)
status={'state':'completed','duration_s':time.time()-t,'models':info,'registered_images_unique':len(set(i.name for r in models.values() for i in r.images.values()if i.has_pose)),'pycolmap':p.__version__}
(RUN/'run-status.json').write_text(json.dumps(status,indent=2)+'\n');print('COMPLETE',json.dumps(status),flush=True)
