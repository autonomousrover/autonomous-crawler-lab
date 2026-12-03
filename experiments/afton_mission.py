"""Afton data preparation and terrain-following trajectory, never a traction claim.

Original photographs, source-camera replay and rendered rover-camera geometry are
separate products. Coordinates are projected in metres with GDAL; map viewport
positions and uncalibrated image altitudes never substitute for terrain survey.
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib,json,math,platform,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps,__version__ as pillow_version

START='395156489439573';END='158824346750002'
ROOT=Path(__file__).resolve().parents[1]

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda:stream.read(1024*1024),b''):h.update(part)
    return h.hexdigest()

def write_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')

def ordered_interval(rows,start,end):
    ids=[r['id'] for r in rows]
    if len(set(ids))!=len(ids) or start not in ids or end not in ids:raise ValueError('Missing/duplicate endpoint or frame identity')
    ordered=sorted(rows,key=lambda r:(r['captured_at'],r['id']))
    a,b=[next(i for i,r in enumerate(ordered) if r['id']==key) for key in [start,end]]
    if a>b:raise ValueError('Requested endpoint order contradicts capture time')
    chosen=ordered[a:b+1]
    if any(y['captured_at']<=x['captured_at'] for x,y in zip(chosen,chosen[1:])):raise ValueError('Ambiguous capture ordering')
    if len({r.get('sequence') for r in chosen})!=1:raise ValueError('Route spans different sequences')
    return chosen

def project_coordinates(coordinates):
    text=''.join(f'{lon} {lat} 0\n' for lon,lat in coordinates)
    result=subprocess.run(['gdaltransform','-s_srs','EPSG:4326','-t_srs','EPSG:6344'],input=text,text=True,check=True,capture_output=True)
    points=np.array([[float(v) for v in line.split()[:2]] for line in result.stdout.splitlines()])
    if points.shape!=(len(coordinates),2) or not np.isfinite(points).all():raise ValueError('Coordinate transformation failed')
    return points

def sample_dem(grid,affine,x,y):
    if affine[2]!=0 or affine[4]!=0:raise ValueError('Rotated raster not supported')
    col=(x-affine[0])/affine[1]-.5;row=(y-affine[3])/affine[5]-.5
    if not (0<=col<=grid.shape[1]-1 and 0<=row<=grid.shape[0]-1):raise ValueError('Terrain sample outside raster coverage')
    c=min(int(col),grid.shape[1]-2);r=min(int(row),grid.shape[0]-2);dx=col-c;dy=row-r
    cells=np.array([grid[r,c],grid[r,c+1],grid[r+1,c],grid[r+1,c+1]],float)
    if not np.isfinite(cells).all() or np.any(cells < -1000):raise ValueError('Terrain sample contains nodata')
    return float(cells@np.array([(1-dx)*(1-dy),dx*(1-dy),(1-dx)*dy,dx*dy]))

def ground_frame(direction,dzdx,dzdy):
    heading=np.asarray(direction,dtype=float);heading/=np.linalg.norm(heading)
    forward=np.array([*heading,float(np.array([dzdx,dzdy])@heading)])
    forward/=np.linalg.norm(forward)
    up=np.array([-dzdx,-dzdy,1.]);up/=np.linalg.norm(up)
    left=np.cross(up,forward);left/=np.linalg.norm(left)
    return np.column_stack([forward,left,np.cross(forward,left)])

def resample_route(points,spacing):
    points=np.asarray(points,dtype=float)
    if spacing<=0 or len(points)<2:raise ValueError('Need positive spacing and at least two route points')
    points=points[np.r_[True,np.linalg.norm(np.diff(points,axis=0),axis=1)>1e-9]]
    distance=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    if distance[-1]<=0:raise ValueError('Zero-length route')
    query=np.r_[np.arange(0,distance[-1],spacing),distance[-1]]
    return np.column_stack([np.interp(query,distance,points[:,i]) for i in range(points.shape[1])]),query

def environment():
    return {'python':platform.python_version(),'numpy':np.__version__,'Pillow':pillow_version,
            'GDAL':subprocess.check_output(['gdalinfo','--version'],text=True).strip(),
            'platform':platform.platform(),'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()}

def prepare_photos(source,output):
    rows=ordered_interval([json.loads(p.read_text()) for p in (source/'metadata').glob('*.json')],START,END)
    coordinates=[r['geometry']['coordinates'] for r in rows];points=project_coordinates(coordinates)
    distances=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    frames=[];metadata=[];originals=[]
    for i,(row,point) in enumerate(zip(rows,points)):
        ident=row['id'];original=source/'images'/f'{ident}.jpg'
        image=ImageOps.exif_transpose(Image.open(original)).convert('RGB')
        if image.size!=(row['width'],row['height']):raise ValueError('Metadata/photo dimensions differ: '+ident)
        variants={}
        for name,size,mono in [('replay',(1024,768),False),('rgb640',(640,480),False),('gray320',(320,240),True)]:
            target=output/'images'/name/f'{ident}.jpg';target.parent.mkdir(parents=True,exist_ok=True)
            small=image.resize(size,Image.Resampling.LANCZOS)
            if mono:small=small.convert('L')
            small.save(target,quality=87,optimize=True)
            variants[name]={'path':str(target.relative_to(output)),'width':size[0],'height':size[1],'sha256':digest(target)}
        gray=np.asarray(image.convert('L').resize((640,480)),dtype=float)
        lap=-4*gray[1:-1,1:-1]+gray[2:,1:-1]+gray[:-2,1:-1]+gray[1:-1,2:]+gray[1:-1,:-2]
        item={'index':i,'id':ident,'longitude':coordinates[i][0],'latitude':coordinates[i][1],
              'easting_m':float(point[0]),'northing_m':float(point[1]),'capture_ms':row['captured_at'],
              'capture_s':(row['captured_at']-rows[0]['captured_at'])/1000,'distance_raw_gps_m':float(distances[i]),
              'heading_metadata_deg':row.get('compass_angle'),'computed_rotation':row.get('computed_rotation'),
              'camera_parameters':row.get('camera_parameters'),'variants':variants,
              'laplacian_variance_640':float(lap.var()),'image_url':f'https://www.mapillary.com/app/?pKey={ident}',
              'creator':row['creator'],'original_sha256':digest(original),'original_bytes':original.stat().st_size}
        frames.append(item);originals.append({'path':f'images/{ident}.jpg','sha256':item['original_sha256'],'bytes':item['original_bytes']})
        metadata.append({k:v for k,v in row.items() if not k.endswith('_url')})
    deltas=np.diff([r['captured_at'] for r in rows])/1000
    mission={'schema_version':1,'stage_id':'afton-imagery-route-030','sequence':rows[0]['sequence'],
             'start_image':START,'end_image':END,'crs':'EPSG:6344','frames':frames,
             'license':'CC-BY-SA-4.0','license_url':'https://creativecommons.org/licenses/by-sa/4.0/',
             'creator':rows[0]['creator'],'scope':'Recorded source-camera photos and metadata; not a rover-height recording or navigation test.'}
    write_json(output/'photos.json',mission);write_json(output/'metadata.json',metadata)
    write_json(output/'original-image-manifest.json',{'files':originals,'total_bytes':sum(x['bytes'] for x in originals)})
    features=[{'type':'Feature','geometry':{'type':'LineString','coordinates':coordinates},'properties':{'role':'Raw Mapillary photo positions','sequence':mission['sequence'],'horizontal_accuracy':'Not supplied; not surveyed GLONASS ground truth'}}]
    features += [{'type':'Feature','geometry':r['geometry'],'properties':{'id':r['id'],'capture_ms':r['captured_at'],'creator':r['creator']['username']}} for r in rows]
    write_json(output/'route.geojson',{'type':'FeatureCollection','features':features})
    from xml.sax.saxutils import escape
    gpx='<?xml version="1.0"?><gpx version="1.1" creator="Autonomous Crawler Lab" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Afton Mapillary photo route</name><trkseg>'
    for row in frames:
        time=datetime.fromtimestamp(row['capture_ms']/1000,timezone.utc).isoformat().replace('+00:00','Z')
        gpx+=f'<trkpt lat="{row["latitude"]}" lon="{row["longitude"]}"><time>{time}</time><name>{escape(row["id"])}</name></trkpt>'
    (output/'route.gpx').write_text(gpx+'</trkseg></trk></gpx>\n')
    stats={'frames':len(frames),'duration_s':float(frames[-1]['capture_s']),'capture_interval_min_s':float(deltas.min()),'capture_interval_max_s':float(deltas.max()),
           'raw_gps_length_m':float(distances[-1]),'endpoint_chord_m':float(np.linalg.norm(points[-1]-points[0])),
           'max_gap_m':float(np.linalg.norm(np.diff(points,axis=0),axis=1).max()),'original_bytes':sum(x['bytes'] for x in originals),
           'start':[frames[0]['longitude'],frames[0]['latitude']],'end':[frames[-1]['longitude'],frames[-1]['latitude']],
           'executed_at':datetime.now(timezone.utc).isoformat(),'runtime':environment(),
           'image_transform':'Lanczos resize only; same photographed viewpoint, 4:3 aspect ratio. Grayscale preset is a processing choice, not a calibrated rover sensor.',
           'positioning':'API image GPS; source uncertainty unknown. Perfect GNSS is a later simulation assumption, not a claim about original coordinates.'}
    write_json(output/'route-summary.json',stats)
    attribution='\n'.join(f'- [{r["id"]}]({r["image_url"]}) by [{r["creator"]["username"]}](https://www.mapillary.com/app/?username={r["creator"]["username"]}) — CC BY-SA 4.0; replay variants resized, gray320 converted to grayscale.' for r in frames)
    (output/'ATTRIBUTION.md').write_text('# Afton photo attribution\n\nImages by Mapillary contributor **allen**, captured 2022-09-07.\n\nLicense: https://creativecommons.org/licenses/by-sa/4.0/\n\n'+attribution+'\n')
    make_route_figure(output,mission,stats)
    write_json(output/'phase030-manifest.json',{'stage_id':'afton-imagery-route-030','runtime':stats['runtime'],'executed_at':stats['executed_at'],
               'inputs':[{'path':'metadata/'+r['id']+'.json','sha256':digest(source/'metadata'/f'{r["id"]}.json')} for r in rows],
               'outputs':[{'path':str(p.relative_to(output)),'sha256':digest(p)} for p in sorted(output.rglob('*')) if p.is_file() and p.name!='phase030-manifest.json']})
    return stats

def make_route_figure(output,mission,stats):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    frames=mission['frames'];x=np.array([r['easting_m'] for r in frames]);y=np.array([r['northing_m'] for r in frames])
    fig=plt.figure(figsize=(12,7),layout='constrained');gs=fig.add_gridspec(2,3,height_ratios=[1.3,1])
    ax=fig.add_subplot(gs[0,:]);ax.plot(x-x[0],y-y[0],color='#256052',lw=2);sc=ax.scatter(x-x[0],y-y[0],c=[r['capture_s'] for r in frames],s=13,cmap='viridis')
    ax.scatter([0,x[-1]-x[0]],[0,y[-1]-y[0]],marker='s',color=['#2a944f','#c56d35'],s=55)
    ax.set(xlabel='East from first photo (m)',ylabel='North from first photo (m)',title=f'{len(frames)} actual photo positions · {stats["raw_gps_length_m"]:.1f} m raw GPS polyline · 2 s capture spacing');ax.axis('equal');ax.grid(alpha=.2);fig.colorbar(sc,ax=ax,label='Source capture time (s)')
    for col,index in enumerate([0,len(frames)//2,len(frames)-1]):
        row=frames[index];a=fig.add_subplot(gs[1,col]);a.imshow(Image.open(output/row['variants']['replay']['path']));a.axis('off');a.set_title(f'Frame {index+1} · {row["capture_s"]:.0f} s')
    fig.suptitle('Afton real-image route | Photos: allen / Mapillary / CC BY-SA 4.0\nOriginal viewpoint; GPS accuracy and camera height uncalibrated',fontsize=12)
    fig.savefig(output/'route-overview.png',dpi=150);plt.close(fig)

def make_trajectory(route_xy,grid,affine,origin,speed_m_s=.15):
    """Ideal centerline following on sampled DEM; no motor/contact integration."""
    if speed_m_s<=0:raise ValueError('Speed must be positive')
    xy,station=resample_route(route_xy,.25);origin=np.asarray(origin,float)
    camera_offset=np.array([.0065,0,.228]);rows=[]
    for i,(point,s) in enumerate(zip(xy,station)):
        a=np.array([np.interp(max(0,s-1),station,xy[:,k]) for k in range(2)])
        b=np.array([np.interp(min(station[-1],s+1),station,xy[:,k]) for k in range(2)])
        x,y=point;z=sample_dem(grid,affine,x,y)
        gx=(sample_dem(grid,affine,x+1,y)-sample_dem(grid,affine,x-1,y))/2
        gy=(sample_dem(grid,affine,x,y+1)-sample_dem(grid,affine,x,y-1))/2
        rotation=ground_frame(b-a,gx,gy);ground=np.array([x,y,z])-origin
        chassis=ground+.055*rotation[:,2];camera=chassis+rotation@camera_offset
        rows.append({'index':i,'distance_m':float(s),'t_s':float(s/speed_m_s),'ground_position_m':ground.tolist(),
                     'position_m':chassis.tolist(),'rotation_columns':rotation.T.flatten().tolist(),
                     'camera_position_m':camera.tolist(),'camera_direction':rotation[:,0].tolist(),'camera_up':rotation[:,2].tolist(),
                     'pitch_deg':float(np.degrees(np.arctan2(rotation[2,0],np.linalg.norm(rotation[:2,0])))),
                     'cross_slope_deg':float(np.degrees(np.arctan2(rotation[2,1],np.linalg.norm(rotation[:2,1]))))})
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--photo-source',type=Path,required=True);p.add_argument('--output',type=Path,default=ROOT/'results/afton')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);print(json.dumps(prepare_photos(a.photo_source,a.output),indent=2))
