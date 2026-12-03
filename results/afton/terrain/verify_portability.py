from qgis.core import *
import pathlib,shutil,json,os,sys
p=pathlib.Path(__file__).resolve().parent;dest=p/'portability-check';dest.mkdir(exist_ok=True)
for name in ['afton_terrain.qgz','afton_terrain.gpkg','afton_dem_05m_cogclip.tif','afton_hillshade.tif','route_profile.png']:shutil.copy2(p/name,dest/name)
app=QgsApplication([],False);app.setPrefixPath('/Applications/QGIS-final-4_2_3.app/Contents/MacOS',True);app.initQgis();q=QgsProject.instance();ok=q.read(str(dest/'afton_terrain.qgz'));layers=[dict(name=l.name(),valid=l.isValid(),source=l.source()) for l in q.mapLayers().values()];result=dict(project_read=ok,layer_count=len(layers),all_valid=all(l['valid'] for l in layers),all_sources_in_copied_directory=all(str(dest) in l['source'] for l in layers),layers=layers);p.joinpath('portability_result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));sys.stdout.flush();os._exit(0)
