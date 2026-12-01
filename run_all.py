"""Run the subsystem sequence and record the exact numerical source inventory."""
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR','/tmp/crawler-mpl')
os.environ.setdefault('XDG_CACHE_HOME','/tmp/crawler-cache')
manifest={'started_utc':datetime.now(timezone.utc).isoformat(),'python':sys.version,'platform':platform.platform(),
          'base_commit_before_run':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
          'source_inventory_note':'Exact executed numerical inputs are identified by input_sha256; base commit may precede uncommitted new inputs.',
          'dependencies':{p:importlib.metadata.version(p) for p in ('numpy','scipy','matplotlib','pvlib','mujoco','pytest')},'modules':{}}
for name in ('mechanics','drive_navigation','energy_compute','electrical','mission'):
    module=importlib.import_module('experiments.'+name)
    result=module.run(ROOT/'results'/name)
    json.dumps(result,allow_nan=False)
    manifest['modules'][name]={'summary':'results/'+name+'/summary.json'}
    print('Executed',name,flush=True)
shutil.copy2(ROOT/'results/mission/report.md',ROOT/'notes/mission.md')
manifest['input_sha256']={}
for directory in ('experiments','configs','circuits','tests'):
    for file in sorted((ROOT/directory).rglob('*')):
        if file.is_file() and '__pycache__' not in str(file):
            manifest['input_sha256'][str(file.relative_to(ROOT))]=hashlib.sha256(file.read_bytes()).hexdigest()
for file in [ROOT/'run_all.py',ROOT/'requirements.txt',ROOT/'pcb/build_carrier.py']:
    manifest['input_sha256'][str(file.relative_to(ROOT))]=hashlib.sha256(file.read_bytes()).hexdigest()
manifest['finished_utc']=datetime.now(timezone.utc).isoformat()
(ROOT/'results/run-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Recorded results/run-manifest.json')
