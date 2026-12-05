"""Derive the display index and complete 044 source ZIP from accepted Git objects."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import subprocess
import tarfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
VIEW = ROOT / 'web/interconnect'
BASE = 'eb0e40522717d429df623ba0bcba7dc1d9c7db6e'
CAD = '1bad75fd1d3c325ec945092d500d7b6dd06c1e3c'
FIXTURE = 'e134755b98aa95ed3e54e2e3c9440ea470b1f8cf'
GROUPS = {
    'board': ('7b2b2dc330a766b7015ed6d812951b0448888e19','results/junction-carrier/run-05'),
    'schematic': ('35f8ce6a70b7d1eaeef00d616c2e514f55963162','results/interconnect-schematic/run-09'),
    'fixture': (FIXTURE,'results/rover-breadboard/run-03'),
    'schedule': (FIXTURE,'breadboard/interconnect'),
    'figures': ('9fe9ba7db70555b18c2b573f828f90b3f0e14f44','results/interconnect-review/run-01'),
    'config': (BASE,'configs/interconnect'),
    'market': (BASE,'research/sources/interconnect-2026-12-04')
}
STAGES = ['interconnect-sourcing-043','electrical-interface-closure-044',
          'rover-breadboard-045','junction-carrier-046']


def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args])


def blob(commit,path):
    return git('show',commit+':'+path)


def tree(commit,folder):
    data = git('archive','--format=tar',commit,folder)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for item in archive:
            if item.isfile():
                yield item.name[len(folder)+1:], archive.extractfile(item).read()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def include(group,name):
    if group=='board':
        return not name.startswith(('logs/','source/','fab/')) and not name.endswith('.step')
    if group=='schematic':
        return '/svg/' in name or name.split('/')[-1] in {
            'manifest.json','schematic.pdf','interface-schedule.csv','mating-schedule.csv',
            'erc-disposition.json','pin-net-equivalence.json','footprint-pad-reconciliation.json'}
    if group=='schedule':
        return name.endswith(('.csv','.md'))
    if group=='market':
        return name.endswith(('.json','.md')) and name!='user-request.md'
    return True


def derive():
    assets, files = {}, {}
    for group,(commit,folder) in GROUPS.items():
        for name,raw in tree(commit,folder):
            if not include(group,name):
                continue
            key=group+'/'+name
            files[key]=raw
            assets[key]=dict(commit=commit,source=folder+'/'+name,url='../../'+folder+'/'+name,sha256=digest(raw))
    cases=json.loads(files['fixture/cases.json'])
    note='wire-purchase-and-crimp-fit.json'
    path=GROUPS['market'][1]+'/'+note
    commit='f045c7cf46878b6ff913170f7524585a27d9e947'
    assets['market/'+note]=dict(commit=commit,source=path,url='../../'+path,sha256=digest(blob(commit,path)))
    def seconds(case):
        trial=cases['lifecycle'][case]
        return trial['cut_time_s']-trial['events']['pending'][0]
    def stop_energy(case):
        _,voltage,pack,logic=cases['analog'][case]['final']
        deck=files['fixture/analog/'+case+'/case.cir']
        rail=float(re.search(rb'Vlogic aon 0 ([\d.]+)',deck)[1])
        return -24*(voltage*pack+rail*logic)
    results=dict(aged_seconds=seconds('aged-timeout'),fresh_seconds=seconds('fresh-full-timeout'),
                 stop_wh=[stop_energy('stop-wetting-6V'),stop_energy('stop-wetting-8.4V')],
                 reserve_w=float(re.search(rb'Bload input 0 I=([\d.]+)',files['fixture/analog/reserve-fresh/case.cir'])[1]),
                 deadline_s=cases['settings']['deadline'],low_pi_v=cases['analog']['rail-low']['minimum'][2],
                 counts={k:len(cases[k]) for k in ('analog','lifecycle','qualification')})
    tools=dict(kicad=json.loads(files['schematic/manifest.json'])['kicad_version'],
               fritzing=files['fixture/native/packages.stdout.txt'].decode().splitlines()[0].split()[1],
               ngspice=re.search(rb'ngspice-([\d.]+)',files['fixture/ngspice-version.stdout.txt'])[1].decode(),
               carrier=json.loads(files['board/manifest.json'])['runtime']['version'])
    bundle=io.BytesIO()
    members={}
    with zipfile.ZipFile(bundle,'w') as z:
        for name,raw in tree(CAD,'pcb/interconnect'):
            z.writestr(zipfile.ZipInfo(name),raw,compress_type=zipfile.ZIP_DEFLATED)
            members[name]=digest(raw)
    return dict(assets=assets,results=results,tools=tools,
                bundle=dict(commit=CAD,prefix='pcb/interconnect/',members=members,sha256=digest(bundle.getvalue())),
                notebooks={s:'../../research/notebooks/'+s+'.md' for s in STAGES}),bundle.getvalue()


def encode(data):
    return (json.dumps(data,indent=2)+'\n').encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    data,archive=derive()
    paths=['scripts/build_interconnect_view.py','tests/test_interconnect_study_view.py',
           'tests/check_interconnect_study_view.mjs','tests/test_cost_breakdown.cjs',
           *['web/interconnect/'+n for n in ('index.html','style.css','costs.js','app.js')]]
    revision=git('log','-1','--format=%H','--',*paths).decode().strip()
    inputs={p:digest(blob(revision,p)) for p in paths}
    if any(inputs[p]!=digest((ROOT/p).read_bytes()) for p in paths):
        raise ValueError('Commit viewer inputs before derivation')
    out={'display.json':encode(data),'system-schematics.zip':archive}
    manifest=dict(producer=revision,command='python3 scripts/build_interconnect_view.py',
        python=platform.python_version(),zlib=zlib.ZLIB_RUNTIME_VERSION,inputs=inputs,
        evidence='display.json assets and bundle members list pinned Git inputs',
        derivation='Pending-to-cut elapsed seconds. Stop Wh/day from negative SPICE supply currents × respective source voltages × 24 h. Other values selected verbatim.',
        outputs={k:digest(v) for k,v in out.items()})
    if args.check:
        recorded=json.loads((VIEW/'display-manifest.json').read_bytes())
        for k in ('python','zlib'):
            manifest[k]=recorded[k]
    out['display-manifest.json']=encode(manifest)
    for name,raw in out.items():
        if args.check:
            if (VIEW/name).read_bytes()!=raw:
                raise ValueError('Stale '+name)
        else:
            (VIEW/name).write_bytes(raw)
    print(revision,len(data['assets']),'recorded inputs,',len(data['bundle']['members']),'native files')


if __name__=='__main__':
    main()
