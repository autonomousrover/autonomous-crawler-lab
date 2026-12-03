import urllib.request,urllib.parse,json,re,pathlib,time,hashlib,os
ROOT=pathlib.Path(os.environ.get('AFTON_SOURCE_DIR','/private/tmp/afton-photo-source'))
ROOT.mkdir(parents=True,exist_ok=True)
TOKEN=os.environ['MAPILLARY_ACCESS_TOKEN']
def api(path,params):
 req=urllib.request.Request('https://graph.mapillary.com/'+path+'?'+urllib.parse.urlencode(params),headers={'Authorization':'OAuth '+TOKEN})
 try:
  with urllib.request.urlopen(req,timeout=60) as r: return json.load(r)
 except urllib.error.HTTPError as e: return {'error_http':e.code,'error_body':e.read().decode()}
fields='id,geometry,computed_geometry,captured_at,compass_angle,computed_compass_angle,is_pano,sequence,creator,camera_type,camera_parameters,width,height,altitude,computed_altitude,computed_rotation,exif_orientation,thumb_2048_url,thumb_original_url'
if __name__=='__main__':
 for ident in ['395156489439573','158824346750002']:
  data=api(ident,{'fields':fields})
  (ROOT/(ident+'.json')).write_text(json.dumps(data,indent=2))
  print(ident, json.dumps({k:v for k,v in data.items() if not k.startswith('thumb_')}))
