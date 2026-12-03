"""Render actual same-viewpoint image presets; never synthesize a lower camera."""
from pathlib import Path
import json,platform,subprocess
from datetime import datetime,timezone
from PIL import Image,__version__ as pillow_version
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parents[1];out=root/'results/afton'
frames=json.loads((out/'photos.json').read_text())['frames'];row=frames[61]
fig,axes=plt.subplots(1,3,figsize=(13,4.5),layout='constrained')
for ax,(key,label) in zip(axes,[('replay','1024 × 768 RGB source rendition'),('rgb640','640 × 480 RGB preset'),('gray320','320 × 240 grayscale preset')]):
 ax.imshow(Image.open(out/row['variants'][key]['path']),cmap='gray',vmin=0,vmax=255);ax.axis('off');ax.set_title(label,fontsize=10)
fig.suptitle('Same photographed viewpoint · frame62 · allen / Mapillary / CC BY-SA4.0\nLanczos resizing changes sampling, not camera height, occlusion or perspective',fontsize=11)
fig.savefig(out/'camera-comparison.png',dpi=150);plt.close(fig)
(out/'camera-figure-manifest.json').write_text(json.dumps({'created_at':datetime.now(timezone.utc).isoformat(),'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'python':platform.python_version(),'Pillow':pillow_version,'Matplotlib':matplotlib.__version__,'image_id':row['id'],'inputs':row['variants'],'output':'camera-comparison.png'},indent=2)+'\n')
