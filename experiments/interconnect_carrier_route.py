"""Run one new, immutable placement/DSN/SES import attempt."""
import argparse
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .interconnect_carrier import CAD, NAME, ROOT, write_schematic


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def run(out):
    out.mkdir(exist_ok=False)
    rel=str(out.relative_to(ROOT))
    prefix=['docker','exec','-w','/work','rover-kicad-tools','python3','-m','experiments.interconnect_carrier_native']
    router=ROOT/'.tools/freerouting/freerouting-cli'
    manifest={'producer':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
              'start':stamp(),'platform':platform.platform(),'router_sha256':sha(router),'commands':[]}
    commands=[prefix+['make',rel],[str(router),'--user_data_path='+str(ROOT/'.tools/freerouting/state'),
              '-de',str(out/'junction.dsn'),'-do',str(out/'junction.ses'),'-mt','1','-mp','40'],prefix+['import',rel]]
    try:
        for i,argv in enumerate(commands):
            with (out/f'command-{i}.log').open('w') as log:
                result=subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT)
            manifest['commands'].append({'argv':argv,'returncode':result.returncode})
            result.check_returncode()
        write_schematic()  # pcbnew writes default project rules on SaveBoard; restore the explicit protocol.
        manifest['board_sha256']=sha(CAD/(NAME+'.kicad_pcb'))
    finally:
        manifest['end']=stamp()
        manifest['files']={p.name:sha(p) for p in out.iterdir() if p.is_file()}
        (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    run(parser.parse_args().out.resolve())
