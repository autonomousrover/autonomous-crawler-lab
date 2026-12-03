import runpy,pathlib
globals().update({k:v for k,v in runpy.run_path(str(pathlib.Path(__file__).with_name('acquire-metadata.py'))).items() if not k.startswith('__')})
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
ids=json.load(open(pathlib.Path(__file__).with_name('selected-image-ids.json')))
(ROOT/'metadata').mkdir(exist_ok=True);(ROOT/'images').mkdir(exist_ok=True)
def one(ident):
 p=ROOT/'metadata'/f'{ident}.json'
 if p.exists(): data=json.loads(p.read_text())
 else:
  data=api(ident,{'fields':fields});p.write_text(json.dumps(data,indent=2))
 if 'error_http' in data: return ident,False,data['error_http']
 dest=ROOT/'images'/f'{ident}.jpg'
 if not dest.exists():
  with urllib.request.urlopen(data['thumb_original_url'],timeout=120) as r: raw=r.read()
  if raw[:2]!=b'\xff\xd8': return ident,False,'not_jpeg'
  dest.write_bytes(raw)
 raw=dest.read_bytes()
 return ident,True,{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
results=[]
with ThreadPoolExecutor(max_workers=4) as pool:
 futures=[pool.submit(one,x) for x in ids]
 for f in as_completed(futures):
  try: r=f.result()
  except Exception as e: r=('unknown',False,str(type(e))+': '+str(e).split('?')[0])
  results.append(r)
  if len(results)%10==0 or not r[1]: print(f'{len(results)}/{len(ids)} done, latest {r[0]} success={r[1]}',flush=True)
(ROOT/'downloads.json').write_text(json.dumps(results,indent=2))
print('Finished',sum(bool(x[1]) for x in results),'of',len(ids),flush=True)
