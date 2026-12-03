from qgis.core import *
from qgis.PyQt.QtGui import QFont
import pathlib,sys,os
p=pathlib.Path(__file__).resolve().parent;app=QgsApplication([],False);app.setPrefixPath('/Applications/QGIS-final-4_2_3.app/Contents/MacOS',True);app.initQgis();pr=QgsProject.instance();pr.read(str(p/'afton_terrain.qgz'))
for layout in pr.layoutManager().layouts():pr.layoutManager().removeLayout(layout)
l=QgsPrintLayout(pr);l.initializeDefaults();l.setName('Afton terrain and profile');l.pageCollection().pages()[0].setPageSize(QgsLayoutSize(297,210))
def text(s,x,y,w,h,size):
 a=QgsLayoutItemLabel(l);a.setText(s);a.setFont(QFont('Helvetica',size));l.addLayoutItem(a);a.attemptMove(QgsLayoutPoint(x,y));a.attemptResize(QgsLayoutSize(w,h));return a
def pic(file,x,y,w,h):
 a=QgsLayoutItemPicture(l);l.addLayoutItem(a);a.setResizeMode(QgsLayoutItemPicture.Zoom);a.setPicturePath(str(p/file));a.attemptMove(QgsLayoutPoint(x,y));a.attemptResize(QgsLayoutSize(w,h));return a
text('AFTON / photographed trail ascent',10,6,275,12,16)
pic('qgis_map.png',10,23,165,118)
text('TERRAIN SOURCES\n\nYellow: DNR route, 0.5 m stations\nRed: 122 raw photo GPS locations\nOrange: raw GPS track\nPurple: 25%, 50%, 75% cross sections\nBlue: official DNR trails and roads\n\nDEM: 0.5 m cells, NAVD88 / Geoid18\nLidar flight: 14 May 2022\nPhotos: 7 September 2022\nDNR centerline: 187.5 m; rise 33.9 m\nMean grade: 18.1%; GPS offset median 2.8 m\n\nSmall roots remain unresolved by this DEM.',181,25,105,116,9)
pic('route_profile.png',10,145,165,60)
pic('cross_sections.png',181,146,105,57)
pr.layoutManager().addLayout(l);assert pr.write();ex=QgsLayoutExporter(l);print(ex.exportToImage(str(p/'qgis_layout.png'),QgsLayoutExporter.ImageExportSettings()));sys.stdout.flush();os._exit(0)
