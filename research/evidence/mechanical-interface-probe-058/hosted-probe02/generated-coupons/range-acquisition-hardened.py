import hashlib,io,json,subprocess,urllib.request,urllib.error,urllib.parse,zipfile,datetime
from pathlib import Path
AID=16035974089
SIZE=38910680
DIGEST='a640d1fddcbbe22712b37fbd18598f7eb7031345657536a6b526283d7255189e'
EXPECTED='cd31ec1c7d4d3ba65a178aa93fc5167360349e3376a4ae02e40dfd33d3252a35'
ROOT=Path.cwd(); private=ROOT/'.tools/probe058-pose-range-hardened';private.mkdir(exist_ok=True)
audit={'artifact_id':AID,'archive_bytes':SIZE,'provider_archive_sha256':DIGEST,'full_archive_sha256_independently_checked':False,'method':'Bounded HTTP206 reads of one ZIP member; whole archive not downloaded','max_body_bytes':1024*1024,'ranges':[]}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
class SparseArchive:
 def __init__(self,url):self.url=url;self.position=0;self.total=0;self.etag=None
 def seekable(self):return True
 def tell(self):return self.position
 def seek(self,offset,whence=0):
  self.position=offset if whence==0 else self.position+offset if whence==1 else SIZE+offset
  if not 0<=self.position<=SIZE:raise ValueError('Archive seek outside known provider size')
  return self.position
 def read(self,count=-1):
  if count is None or count<0:count=SIZE-self.position
  count=min(count,SIZE-self.position)
  if self.total+count+1>audit['max_body_bytes']:raise ValueError('Bounded range budget exceeded')
  pieces=[]
  while count:
   length=min(count,128*1024);start=self.position;end=start+length-1
   headers={'Range':f'bytes={start}-{end}'}
   if self.etag:headers['If-Match']=self.etag
   with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(self.url,headers=headers),timeout=30) as response:
    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{end}/{SIZE}':raise ValueError('Provider did not honor exact bounded range')
    etag=response.headers.get('ETag')
    if not etag or (self.etag and self.etag!=etag):raise ValueError('Provider archive identity changed')
    self.etag=etag;data=response.read(length+1);self.total+=len(data)
    if len(data)!=length:raise ValueError('Provider range length mismatch')
   self.position+=length;count-=length;pieces.append(data)
   audit['ranges'].append({'start':start,'end':end,'bytes':length,'sha256':hashlib.sha256(data).hexdigest(),'etag':etag})
  return b''.join(pieces)
try:
 meta=json.loads(subprocess.check_output(['gh','api','--hostname','github.com',f'repos/pwdel/autonomous-crawler-lab/actions/artifacts/{AID}']))
 if meta['expired'] or meta['size_in_bytes']!=SIZE or meta['digest']!='sha256:'+DIGEST:raise ValueError('Provider artifact metadata changed')
 github_artifact_token=subprocess.check_output(['gh','auth','token','--hostname','github.com'],text=True).strip()
 request=urllib.request.Request(f'https://api.github.com/repos/pwdel/autonomous-crawler-lab/actions/artifacts/{AID}/zip',headers={'Authorization':'Bearer '+github_artifact_token,'Accept':'application/vnd.github+json'})
 try:
  urllib.request.build_opener(NoRedirect).open(request,timeout=30)
  raise ValueError('Expected provider redirect for range acquisition')
 except urllib.error.HTTPError as redirect:
  if redirect.code not in (301,302,303,307,308):raise
  location=redirect.headers.get('Location','')
 del github_artifact_token,request
 parsed=urllib.parse.urlparse(location)
 if parsed.scheme!='https' or not parsed.hostname or not parsed.hostname.endswith(('.blob.core.windows.net','.actions.githubusercontent.com','.githubusercontent.com')):raise ValueError('Unrecognized provider storage host')
 stream=SparseArchive(location)
 with zipfile.ZipFile(stream) as archive:
  candidates=[info for info in archive.infolist() if Path(info.filename).name=='posed-panel.step.gz']
  if len(candidates)!=1:raise ValueError('Expected unique native coupon member')
  info=candidates[0]
  if info.file_size!=292501 or info.compress_size>512*1024 or Path(info.filename).is_absolute() or '..' in Path(info.filename).parts:raise ValueError('Coupon member outside declared bounds')
  payload=archive.read(info)
  if len(payload)!=292501 or hashlib.sha256(payload).hexdigest()!=EXPECTED:raise ValueError('Coupon differs from native output hash')
 target=ROOT/'research/evidence/mechanical-interface-probe-058/hosted-probe02/generated-coupons/posed-panel.step.gz';target.parent.mkdir(parents=True,exist_ok=True)
 if target.exists():
  if target.read_bytes()!=payload:raise ValueError('Existing coupon differs')
 else:
  with target.open('xb') as file:file.write(payload)
 audit.update(status='verified-native-member',member=info.filename,member_bytes=len(payload),member_sha256=EXPECTED,member_crc32=info.CRC,downloaded_body_bytes=stream.total,source_output_index_sha256='3aa6d72d65230dfdfdb7751db99c2d4eb634488adae1c0c058362039b9584106',saved_path=target.relative_to(ROOT).as_posix(),verified_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
 (private/'acquisition.json').write_text(json.dumps(audit,indent=2)+'\n')
 print(json.dumps({k:audit[k] for k in ['status','downloaded_body_bytes','member_bytes','member_sha256','saved_path']}))
except Exception as error:
 audit.update(status='stopped-without-full-download',error_type=type(error).__name__)
 if isinstance(error,ValueError):audit['reason']=str(error)
 (private/'acquisition.json').write_text(json.dumps(audit,indent=2)+'\n')
 print(json.dumps({k:audit[k] for k in ['status','error_type']}));raise SystemExit(1)
