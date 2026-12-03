from qgis.core import *
from qgis.PyQt.QtCore import *
import json,pathlib,numpy as np
app=QgsApplication([],False);app.setPrefixPath('/Applications/QGIS-final-4_2_3.app/Contents/MacOS',True);app.initQgis()
p=pathlib.Path('/private/tmp/afton-terrain-source');prj=QgsProject.instance();crs=QgsCoordinateReferenceSystem('EPSG:6344');tr=QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4326'),crs,prj)
frames=json.loads(pathlib.Path('/private/tmp/afton-photo-source/manifest.json').read_text())['frames'];pts=[tr.transform(QgsPointXY(f['longitude'],f['latitude'])) for f in frames]
v=QgsVectorLayer(str(p/'dnr_trails.geojson'),'DNR','ogr')
for f in v.getFeatures():
 g=f.geometry();g.transform(tr);dist=[g.distance(QgsGeometry.fromPointXY(pt)) for pt in pts];print(f['objectid'],g.length(),np.percentile(dist,[0,50,100]),g.asWkt()[:100])
for f in v.getFeatures():
 if f['objectid']==17431:
  g=f.geometry();g.transform(tr);s=np.array([g.lineLocatePoint(QgsGeometry.fromPointXY(pt)) for pt in pts]);print('positions',s[0],s[-1],s.min(),s.max(),'length',abs(s[-1]-s[0]),'backtrack',sum(abs(np.diff(s))[np.diff(s)<0]));print(s.tolist())
import os,sys
sys.stdout.flush();os._exit(0)
