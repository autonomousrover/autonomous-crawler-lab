"""Export measured terrain and a declared ideal kinematic Afton rover mission."""
from pathlib import Path
import argparse,json,math
import numpy as np
from PIL import Image
from experiments.afton_mission import ROOT,write_json,digest,environment,make_trajectory

def prepare(terrain,output):
    output.mkdir(parents=True,exist_ok=True)
    info=json.loads((terrain/'terrain_pipeline.json').read_text());raw=info['route']
    xy=np.array([[r['easting_m'],r['northing_m']] for r in raw]);origin=[*xy[0],raw[0]['elevation_m']]
    dem_info=json.loads((terrain/'dem_info.json').read_text());affine=dem_info['geoTransform']
    dem=np.asarray(Image.open(terrain/'afton_dem_05m_cogclip.tif'),dtype=float)
    trace=make_trajectory(xy,dem,affine,origin)
    stations=np.array([r['dnr_station_m'] for r in info['photo_samples']]);monotone=np.maximum.accumulate(np.clip(stations,0,trace[-1]['distance_m']))
    photos=json.loads((output/'photos.json').read_text());captures=np.array([r['capture_s'] for r in photos['frames']])
    for row in trace:
        capture=float(np.interp(row['distance_m'],monotone,captures))
        row['source_photo_index']=int(np.argmin(abs(captures-capture)));row['source_capture_s']=capture
    # Export all source-resolution cells in a margin around the route, not a finer fabricated DEM.
    lo=xy.min(axis=0)-12;hi=xy.max(axis=0)+12
    c0=max(0,int((lo[0]-affine[0])/affine[1]));c1=min(dem.shape[1],int((hi[0]-affine[0])/affine[1])+1)
    r0=max(0,int((hi[1]-affine[3])/affine[5]));r1=min(dem.shape[0],int((lo[1]-affine[3])/affine[5])+1)
    grid=dem[r0:r1,c0:c1]
    if not np.isfinite(grid).all():raise ValueError('Nonfinite terrain mesh')
    mesh={'nx':grid.shape[1],'ny':grid.shape[0],'dx_m':affine[1],'dy_m':affine[5],
          'x0_m':affine[0]+(c0+.5)*affine[1]-origin[0],
          'y0_m':affine[3]+(r0+.5)*affine[5]-origin[1],
          'height_m':np.round(grid-origin[2],4).flatten().tolist(),'resolution_m':.5,
          'scope':'Bilinear sampling/rendering of 0.5m bare-earth lidar-derived DEM; no measured roots, vegetation or wheel-scale contact.'}
    source=(ROOT/'results/solar-routed-clearance/revision-P126-camera100-upright/assembly-meshes.json.gz')
    write_json(output/'terrain-mesh.json',mesh)
    base={'source_commit':environment()['source_commit'],'runtime':environment(),
          'scenario':{'compute':'Raspberry Pi continuously awake','positioning':'Ideal GNSS/GLONASS route position; original photo GPS remains uncertain',
                      'network':'Perfect connectivity/cloud available','power':'Ideal unlimited energy; no motor/Pi power simulation',
                      'navigation':'Prescribed DNR centerline following at assumed0.15m/s; no learned controller or motor/contact dynamics'},
          'origin_projected_m':origin,'crs':'EPSG:6344 + EPSG:5703','rows':trace,
          'source_frame_mapping':'Nearest capture after monotonic projection of actual photo GPS onto DNR centerline; not novel photographic viewpoints.',
          'rover':{'variant':'revision-P126-camera100-upright','cad_origin_mm':[95,65,-28],
                   'chassis_origin_ground_offset_m':.055,'camera_offset_chassis_m':[.0065,0,.228],
                   'camera_diagonal_fov_deg':75,'camera_aspect':16/9,'camera_fov_scope':'Manufacturer nominal Camera Module3 Standard; no intrinsic calibration or sensor noise model',
                   'mesh_path':'../../results/solar-routed-clearance/revision-P126-camera100-upright/assembly-meshes.json.gz','mesh_sha256':digest(source),
                   'base_scope':'Existing generic chassis/wheels under full native CAD payload; provisional Redcat baseline, not a scanned commercial rover'},
          'summary':{'distance_m':trace[-1]['distance_m'],'duration_s':trace[-1]['t_s'],'frames':len(trace),
                     'rise_m':raw[-1]['elevation_m']-raw[0]['elevation_m'],
                     'pitch_min_deg':min(r['pitch_deg'] for r in trace),'pitch_max_deg':max(r['pitch_deg'] for r in trace)},
          'inputs':[{'path':str(p.name),'sha256':digest(p)} for p in [terrain/'terrain_pipeline.json',terrain/'afton_dem_05m_cogclip.tif']],
          'limits':['Kinematic visualization is not evidence of climbability,traction,steering feasibility or autonomous navigation.',
                    'DNR centerline and original image GPS differ; photo capture height/pitch are uncalibrated.',
                    'COLMAP sparse fragments, if displayed, do not supply a full route surface; DEM remains the terrain source.']}
    write_json(output/'mission.json',base)
    figure(output,base)
    return base['summary']

def figure(output,mission):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    rows=mission['rows'];fig,axes=plt.subplots(2,1,figsize=(11,6),layout='constrained',sharex=True)
    s=[r['distance_m'] for r in rows];axes[0].plot(s,[r['ground_position_m'][2]+mission['origin_projected_m'][2] for r in rows],color='#295c4b');axes[0].set(ylabel='NAVD88 elevation (m)',title='Afton DNR centerline ·0.5m lidar-derived terrain')
    axes[1].plot(s,[r['pitch_deg'] for r in rows],label='Forward pitch');axes[1].plot(s,[r['cross_slope_deg'] for r in rows],label='Cross slope');axes[1].set(xlabel='Centerline station (m)',ylabel='Body angle (degrees)');axes[1].legend()
    for a in axes:a.grid(alpha=.2)
    fig.suptitle('Ideal kinematic rover replay · perfect GNSS/connectivity/power · continuously awake Pi\nTerrain orientation only; no traction, steering or ML validation',fontsize=11);fig.savefig(output/'mission-profile.png',dpi=150);plt.close(fig)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--terrain',type=Path,required=True);p.add_argument('--output',type=Path,default=ROOT/'results/afton');a=p.parse_args();print(json.dumps(prepare(a.terrain,a.output),indent=2))
