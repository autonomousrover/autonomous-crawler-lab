from qgis.core import *
from qgis.PyQt.QtCore import QVariant, QSize
from qgis.PyQt.QtGui import QColor,QFont
from osgeo import gdal
import json,pathlib,numpy as np,csv,sys,os,math,shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=pathlib.Path(__file__).resolve().parent
app=QgsApplication([],False);app.setPrefixPath('/Applications/QGIS-final-4_2_3.app/Contents/MacOS',True);app.initQgis()
project=QgsProject.instance();crs=QgsCoordinateReferenceSystem('EPSG:6344');project.setCrs(crs);project.setFilePathStorage(Qgis.FilePathType.Relative)
tr=QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4326'),crs,project)
manifest=json.loads(pathlib.Path('/private/tmp/afton-photo-source/manifest.json').read_text());frames=manifest['frames']
pts=[tr.transform(QgsPointXY(f['longitude'],f['latitude'])) for f in frames]
xy=np.array([[pt.x(),pt.y()] for pt in pts]);raws=np.r_[0,np.cumsum(np.hypot(*np.diff(xy,axis=0).T))]
ras=gdal.Open(str(P/'afton_dem_05m_cogclip.tif'));a=ras.ReadAsArray();gt=ras.GetGeoTransform()
def z(x,y):
 c=(x-gt[0])/gt[1]-.5;r=(y-gt[3])/gt[5]-.5;c0=int(math.floor(c));r0=int(math.floor(r));dx=c-c0;dy=r-r0
 if c0<0 or r0<0 or c0+1>=a.shape[1] or r0+1>=a.shape[0]:return float('nan')
 return float((1-dx)*(1-dy)*a[r0,c0]+dx*(1-dy)*a[r0,c0+1]+(1-dx)*dy*a[r0+1,c0]+dx*dy*a[r0+1,c0+1])
def nearest(x,y):return float(a[int((y-gt[3])/gt[5]),int((x-gt[0])/gt[1])])
dnr=QgsVectorLayer(str(P/'dnr_trails.geojson'),'DNR park trails and roads','ogr')
for f in dnr.getFeatures():
 if f['objectid']==17431: center=f.geometry();center.transform(tr)
loc=np.array([center.lineLocatePoint(QgsGeometry.fromPointXY(p)) for p in pts]);s0=loc[0];s1=loc[-1];length=s1-s0
station=np.r_[np.arange(0,length,.5),length];cpts=[center.interpolate(s+s0).asPoint() for s in station];cx=np.array([p.x() for p in cpts]);cy=np.array([p.y() for p in cpts]);cz=np.array([z(x,y) for x,y in zip(cx,cy)])
grade=(np.interp(np.minimum(station+2.5,length),station,cz)-np.interp(np.maximum(station-2.5,0),station,cz))/(np.minimum(station+2.5,length)-np.maximum(station-2.5,0))*100
# Independent sensitivity route: 7-frame centered moving mean, endpoints fixed, then resample each 0.5 m.
sm=np.column_stack([np.convolve(np.pad(xy[:,k],(3,3),mode='edge'),np.ones(7)/7,mode='valid') for k in [0,1]]);sm[0]=xy[0];sm[-1]=xy[-1];sms=np.r_[0,np.cumsum(np.hypot(*np.diff(sm,axis=0).T))];ss=np.r_[np.arange(0,sms[-1],.5),sms[-1]];sx=np.interp(ss,sms,sm[:,0]);sy=np.interp(ss,sms,sm[:,1]);sz=np.array([z(x,y) for x,y in zip(sx,sy)])
photo_rows=[]
for i,(f,p) in enumerate(zip(frames,pts)):
 q=center.interpolate(loc[i]).asPoint();photo_rows.append(dict(index=i,image_id=f['image_id'],elapsed_seconds=f['elapsed_seconds'],longitude=f['longitude'],latitude=f['latitude'],easting_m=p.x(),northing_m=p.y(),raw_gps_distance_m=float(raws[i]),dnr_station_m=float(loc[i]-s0),dnr_offset_m=math.hypot(p.x()-q.x(),p.y()-q.y()),raw_gps_dem_nearest_m=nearest(p.x(),p.y()),raw_gps_dem_bilinear_m=z(p.x(),p.y()),dnr_dem_bilinear_m=z(q.x(),q.y()),photo_altitude_metadata_m=f.get('altitude'),mapillary_computed_altitude_m=f.get('computed_altitude'),source_url=f['source_url']))
def writecsv(name,rows):
 with (P/name).open('w',newline='') as fp:
  w=csv.DictWriter(fp,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
writecsv('photo_dem_samples.csv',photo_rows)
profile=[dict(station_m=float(s),easting_m=float(x),northing_m=float(y),elevation_m=float(v),grade_5m_pct=float(gr)) for s,x,y,v,gr in zip(station,cx,cy,cz,grade)];writecsv('dnr_route_profile.csv',profile)
writecsv('smoothed_gps_profile.csv',[dict(station_m=float(s),easting_m=float(x),northing_m=float(y),elevation_m=float(v)) for s,x,y,v in zip(ss,sx,sy,sz)])
# cross sections at quarter stations; perpendicular DNR tangent over 2 m, +/-10m each 0.5m
cross=[];crosslines=[]
for frac in [.25,.5,.75]:
 s=length*frac;q=center.interpolate(s+s0).asPoint();l=center.interpolate(s+s0-1).asPoint();r=center.interpolate(s+s0+1).asPoint();dx=r.x()-l.x();dy=r.y()-l.y();norm=math.hypot(dx,dy);n=np.array([-dy,dx])/norm;coords=[]
 for off in np.arange(-10,10.001,.5):
  x=q.x()+off*n[0];y=q.y()+off*n[1];val=z(x,y);cross.append(dict(section_station_m=s,lateral_offset_m=float(off),easting_m=x,northing_m=y,elevation_m=val));coords.append(QgsPointXY(x,y))
 crosslines.append((s,QgsGeometry.fromPolylineXY(coords)))
writecsv('cross_sections.csv',cross)
summary=dict(qgis_version=Qgis.QGIS_VERSION,gdal_version=gdal.VersionInfo('--version'),photo_count=len(frames),dem_cell_m=.5,dem_horizontal_crs='EPSG:6344 NAD83(2011) / UTM15N',dem_vertical_crs='EPSG:5703 NAVD88 height metres; project source uses Geoid18',primary_route='Official DNR State Park Trails Roads feature17431, between nearest points to first and last photo GPS. Original polyline is densified every0.5m; no manual rerouting.',route_length_m=length,start_elevation_m=float(cz[0]),end_elevation_m=float(cz[-1]),net_rise_m=float(cz[-1]-cz[0]),net_grade_pct=float(100*(cz[-1]-cz[0])/length),max_5m_grade_pct=float(np.max(grade)),min_5m_grade_pct=float(np.min(grade)),positive_gain_m=float(np.maximum(np.diff(cz),0).sum()),negative_gain_m=float(-np.minimum(np.diff(cz),0).sum()),raw_gps_track_length_m=float(raws[-1]),smoothed_gps_length_m=float(sms[-1]),dnr_offset_median_m=float(np.median([r['dnr_offset_m'] for r in photo_rows])),dnr_offset_max_m=float(max(r['dnr_offset_m'] for r in photo_rows)),route_spacing_m=.5,vertical_sampling='Bilinear interpolation of bare-earth0.5m source raster at pixel centers. Local grade uses central5m window, shortened at ends.',caveats=['DNR centerline geometry current at download; acquisition/validation date for line not provided. Feature width5-10ft is an attribute, not measured road width.','DEM lidar flight swathMay14,2022; photosSept7,2022. Current DNR map PDFcopyright2024, modifiedMay2026.','GPS has no supplied survey accuracy; offsets and source drift can place samples on banks.','0.5m cell size is not0.5m raw point accuracy, and10cm RMSEz class is not guaranteed per cell under forest.','DEM cannot resolve small roots, reliable wheel-scale roughness, soil traction, vegetation clearance or dynamic contact.','GPS raw and computed altitudes are retained separately, not substituted forNAVD88 elevations.'])
(P/'analysis_summary.json').write_text(json.dumps(summary,indent=2))
# Create a portable GeoPackage with real source DNR attributes and derived route/points.
gpkg=P/'afton_terrain.gpkg'
if gpkg.exists():gpkg.unlink()
first=True
layers=[]
def save(v,name):
 global first
 opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.layerName=name;opt.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteFile if first else QgsVectorFileWriter.CreateOrOverwriteLayer
 result=QgsVectorFileWriter.writeAsVectorFormatV3(v,str(gpkg),project.transformContext(),opt)
 if result[0]!=QgsVectorFileWriter.NoError:raise RuntimeError(result)
 first=False;return QgsVectorLayer(str(gpkg)+'|layername='+name,v.name(),'ogr')
def memory(name,geom,fields,features):
 v=QgsVectorLayer(geom+'?crs=EPSG:6344',name,'memory');dp=v.dataProvider();dp.addAttributes([QgsField(n,t) for n,t in fields]);v.updateFields()
 for geometry,attrs in features:
  f=QgsFeature(v.fields());f.setGeometry(geometry);f.setAttributes(attrs);dp.addFeatures([f])
 v.updateExtents();return v
# DNR original retains EPSG4326, packaged unchanged.
dnr=save(dnr,'dnr_trails')
route=save(memory('DNR route / 0.5 m stations','LineString',[('method',QVariant.String)],[(QgsGeometry.fromPolylineXY([QgsPointXY(x,y) for x,y in zip(cx,cy)]),['DNR17431;0.5m densification'])]),'route_dnr')
raw=save(memory('Raw photo GPS track','LineString',[('length_m',QVariant.Double)],[(QgsGeometry.fromPolylineXY(pts),[float(raws[-1])])]),'raw_photo_track')
smoothed=save(memory('7-frame meanGPS sensitivity','LineString',[('length_m',QVariant.Double)],[(QgsGeometry.fromPolylineXY([QgsPointXY(x,y) for x,y in zip(sx,sy)]),[float(sms[-1])])]),'smoothed_gps')
fields=[('index',QVariant.Int),('image_id',QVariant.String),('elapsed_s',QVariant.Double),('station_m',QVariant.Double),('offset_m',QVariant.Double),('dem_raw_m',QVariant.Double),('dem_dnr_m',QVariant.Double),('source_url',QVariant.String)]
photos=save(memory('Photo GPS / 122 frames','Point',fields,[(QgsGeometry.fromPointXY(p),[r['index'],r['image_id'],r['elapsed_seconds'],r['dnr_station_m'],r['dnr_offset_m'],r['raw_gps_dem_bilinear_m'],r['dnr_dem_bilinear_m'],r['source_url']]) for p,r in zip(pts,photo_rows)]),'photos')
cs=save(memory('Cross sections / 25%, 50%, 75%','LineString',[('station_m',QVariant.Double)],[(g,[s]) for s,g in crosslines]),'cross_sections')
samples=save(memory('Route DEM samples /0.5m','Point',[('station_m',QVariant.Double),('elev_m',QVariant.Double),('grade_pct',QVariant.Double)],[(QgsGeometry.fromPointXY(QgsPointXY(x,y)),[float(s),float(v),float(gr)]) for s,x,y,v,gr in zip(station,cx,cy,cz,grade)]),'route_samples')
# GIS styles and hillshade base.
dem=QgsRasterLayer(str(P/'afton_dem_05m_cogclip.tif'),'DEM /0.5m NAVD88 metres');hs=QgsRasterLayer(str(P/'afton_hillshade.tif'),'Terrain hillshade / derived DEM')
for layer in [dem,hs,dnr,smoothed,raw,route,cs,photos,samples]:
 if not layer.isValid():raise RuntimeError('Invalid layer '+layer.name())
 project.addMapLayer(layer)
for layer,color,width,style in [(dnr,'#90c4cf',.65,'solid'),(raw,'#ff9040',.45,'dash'),(smoothed,'#b795db',.55,'dash'),(route,'#ffe154',1.05,'solid'),(cs,'#5d215f',.7,'dash')]:layer.renderer().setSymbol(QgsLineSymbol.createSimple({'line_color':color,'line_width':str(width),'line_style':style}))
photos.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#d74b35','outline_color':'white','outline_width':'.1','size':'1.2'}));samples.renderer().setSymbol(QgsMarkerSymbol.createSimple({'name':'circle','color':'#ffe154','outline_style':'no','size':'.65'}))
# Sample layer and alternative smoothed track kept available but hidden by default.
project.layerTreeRoot().findLayer(samples.id()).setItemVisibilityChecked(False);project.layerTreeRoot().findLayer(smoothed.id()).setItemVisibilityChecked(False);project.layerTreeRoot().findLayer(dem.id()).setItemVisibilityChecked(False)
maplayers=[photos,route,raw,cs,dnr,hs]
project.layerTreeRoot().setHasCustomLayerOrder(True);project.layerTreeRoot().setCustomLayerOrder([photos,route,raw,cs,dnr,smoothed,samples,hs,dem])
extent=QgsRectangle(517950,4965250,518300,4965500);project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(extent,crs))
# Profile artifact plotted from saved numerical values.
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(2,1,figsize=(11,5.6),gridspec_kw={'height_ratios':[2,1]},sharex=True)
axes[0].plot(station,cz,color='#154c55',lw=2,label='DNR centerline /0.5m DEM bilinear');axes[0].scatter([r['dnr_station_m'] for r in photo_rows],[r['raw_gps_dem_bilinear_m'] for r in photo_rows],s=7,color='#d5793b',alpha=.65,label='DEM at raw photo GPS')
axes[0].set_ylabel('NAVD88 elevation (m)');axes[0].legend(loc='upper left',fontsize=8);axes[0].grid(alpha=.2);axes[1].plot(station,grade,color='#1c6c78');axes[1].set_ylabel('5 m grade (%)');axes[1].set_xlabel('Distance along official DNR centerline (m)');axes[1].grid(alpha=.2)
fig.suptitle('Afton photographed ascent — DEM profile, not wheel contact geometry',ha='left',x=.08,fontsize=13);fig.tight_layout();fig.savefig(P/'route_profile.png',dpi=160);plt.close(fig)
fig,ax=plt.subplots(figsize=(10,4))
for frac in [.25,.5,.75]:
 rows=[r for r in cross if abs(r['section_station_m']-length*frac)<.001];mid=rows[len(rows)//2]['elevation_m'];ax.plot([r['lateral_offset_m'] for r in rows],[r['elevation_m']-mid for r in rows],label=f'{frac*100:.0f}% /station {length*frac:.1f}m')
ax.set(xlabel='Lateral distance from DNR centerline (m)',ylabel='Elevation relative to center (m)',title='Terrain cross sections — GPS and trail alignment uncertainty remains');ax.axvline(0,color='gray',lw=.5);ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(P/'cross_sections.png',dpi=160);plt.close(fig)
# Actual QGIS print layout + rendered map.
layout=QgsPrintLayout(project);layout.initializeDefaults();layout.setName('Afton terrain and profile');layout.pageCollection().pages()[0].setPageSize(QgsLayoutSize(297,210))
label=QgsLayoutItemLabel(layout);label.setText('AFTON / photographed trail ascent');label.setFont(QFont('Helvetica',16));layout.addLayoutItem(label);label.attemptMove(QgsLayoutPoint(10,6));label.attemptResize(QgsLayoutSize(275,12))
item=QgsLayoutItemMap(layout);layout.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(10,23));item.attemptResize(QgsLayoutSize(161,174));item.setCrs(crs);item.setLayers(maplayers);item.setKeepLayerSet(True);item.zoomToExtent(extent)
legend=QgsLayoutItemLegend(layout);layout.addLayoutItem(legend);legend.setTitle('Sources and geometry');legend.setLinkedMap(item);legend.setAutoUpdateModel(False)
for l in [dem,smoothed,samples,hs]:legend.model().rootGroup().removeLayer(l)
legend.attemptMove(QgsLayoutPoint(181,28));legend.attemptResize(QgsLayoutSize(100,55))
notes=QgsLayoutItemLabel(layout);notes.setText(f'DEM cell: 0.5 m | lidar: 14 May 2022\nPhotos: 7 September 2022 | 122 frames\nDNR route: {length:.1f} m | rise: {cz[-1]-cz[0]:.1f}m\nMean grade: {100*(cz[-1]-cz[0])/length:.1f}%\nRaw GPS median offset: {summary["dnr_offset_median_m"]:.1f}m\n\n0.5 m cells do not measure small roots.\nCurrent DNR centerline is not surveyed\nphoto alignment. NAVD88 / Geoid18.');notes.setFont(QFont('Helvetica',9));layout.addLayoutItem(notes);notes.attemptMove(QgsLayoutPoint(179,73));notes.attemptResize(QgsLayoutSize(108,70))
picture=QgsLayoutItemPicture(layout);layout.addLayoutItem(picture);picture.attemptMove(QgsLayoutPoint(178,144));picture.attemptResize(QgsLayoutSize(108,55));picture.setPicturePath(str(P/'route_profile.png'))
project.layoutManager().addLayout(layout);project.setFileName(str(P/'afton_terrain.qgz'));assert project.write()
exporter=QgsLayoutExporter(layout);code=exporter.exportToImage(str(P/'qgis_layout.png'),QgsLayoutExporter.ImageExportSettings());print('layout export',code)
settings=QgsMapSettings();settings.setDestinationCrs(crs);settings.setLayers(maplayers);settings.setExtent(extent);settings.setOutputSize(QSize(1400,1000));settings.setBackgroundColor(QColor('white'));job=QgsMapRendererParallelJob(settings);job.start();job.waitForFinished();job.renderedImage().save(str(P/'qgis_map.png'))
(P/'qgis_build_result.json').write_text(json.dumps(dict(layers=[dict(name=l.name(),valid=l.isValid(),source=l.source()) for l in project.mapLayers().values()],layout_export=int(code),project_write=True,summary=summary),indent=2));print(json.dumps(summary,indent=2));sys.stdout.flush();os._exit(0)
