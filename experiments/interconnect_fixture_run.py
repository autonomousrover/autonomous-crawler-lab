"""Freeze-aware stage recorder. Run from the repository root, with the versioned CAD container."""
import argparse
import csv
from datetime import datetime,timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
from . import interconnect_breadboard as bb
from . import interconnect_electrical as elec

ROOT=bb.ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


def stamp():
    return datetime.now(timezone.utc).isoformat()


def run_command(argv,out,label):
    p=subprocess.run(argv,cwd=ROOT,capture_output=True)
    (out/(label+'.stdout.txt')).write_bytes(p.stdout)
    (out/(label+'.stderr.txt')).write_bytes(p.stderr)
    if p.returncode:
        raise RuntimeError(f'{label} exited {p.returncode}; preserved both streams')
    return dict(argv=argv,exit=p.returncode,stdout=label+'.stdout.txt',stderr=label+'.stderr.txt')


def audit_export(fzz,svg):
    with ZipFile(fzz) as z:
        sketch=ET.fromstring(z.read('rover.fz'))
        parts={v.get('moduleId'):v for v in [ET.fromstring(z.read(n)) for n in z.namelist() if n.endswith('.fzp')]}
    native=ET.parse(svg)
    xmlparts={int(v.get('partID')):v for v in native.iter() if v.get('partID')}
    wire_count=0
    pins=0
    group_map={}
    for inst in sketch.findall('instances/instance'):
        id_=int(inst.get('modelIndex'))*10
        element=xmlparts[id_]
        name=inst.findtext('title')
        group_map[name]=id_
        view=inst.find('views/breadboardView/geometry')
        if inst.get('moduleIdRef')=='WireModuleID':
            # Fritzing exporter uses 1000 units per inch, origin at the minimum part x/y.
            x,y=float(view.get('x'))-20,float(view.get('y'))-20
            expected=np.array([x,y,x+float(view.get('x2')),y+float(view.get('y2'))])*1000/90
            line=element.find('.//{*}line')
            actual=[float(line.get(k)) for k in ('x1','y1','x2','y2')]
            if max(abs(expected-actual))>.12:
                raise ValueError(f'{name} incorrect exported geometry {expected} {actual}')
            wire_count+=1
        elif name.startswith('BB') and name in ('BB1','BB2'):
            assert len(element.findall('.//{*}circle'))>=400
        else:
            part=parts[inst.get('moduleIdRef')]
            portlist=part.findall('connectors/connector')
            circles=element.findall('.//{*}circle')
            labels=[e.text or '' for e in element.findall('.//{*}text')]
            if len(circles)!=len(portlist) or not all(any(v.startswith(p.get('name')+' ') for v in labels) for p in portlist):
                raise ValueError(f'{name} missing visible pins/labels in exported native view')
            pins+=len(portlist)
    return dict(checked_wires=wire_count,checked_custom_pins=pins,checked_instances=len(group_map),part_ids=group_map)


def run(out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    root_out=out.relative_to(ROOT)
    out.mkdir(parents=True,exist_ok=False)
    source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    inputs=[p for p in bb.OUT.rglob('*') if p.is_file()]
    inputs+=[ROOT/p for p in ['experiments/interconnect_breadboard.py','experiments/interconnect_electrical.py',
                              'experiments/interconnect_fixture_run.py','tests/test_interconnect_breadboard.py','tests/test_interconnect_electrical.py','tests/check_interconnect_fixture_view.mjs',
                              'configs/interconnect/model.json','configs/interconnect/construction.json','configs/interconnect/protocol.json',
                              'configs/interconnect/requirements.json','configs/interconnect/operating-envelopes.json',
                              'research/notebooks/rover-breadboard-045.md','research/sources/interconnect-2026-12-04/power-reference-audit.md']]
    inputs+=[bb.RUN/f for f in ['netlist.xml','interface-schedule.csv','mating-schedule.csv','wire-cut-list.csv','service-source-injection.json']]
    man=dict(source_commit=source,accepted_schematic_source='1bad75fd1d3c325ec945092d500d7b6dd06c1e3c',
             accepted_schematic_evidence='35f8ce6a70b7d1eaeef00d616c2e514f55963162',start_utc=stamp(),argv=sys.argv,
             python=sys.version,platform=platform.platform(),numpy=np.__version__,matplotlib=matplotlib.__version__,commands=[])
    man['inputs']={}
    for path in inputs:
        rel=str(path.relative_to(ROOT))
        blob=subprocess.check_output(['git','show',source+':'+rel],cwd=ROOT)
        if hashlib.sha256(blob).hexdigest()!=sha(path):
            raise ValueError(f'unfrozen input {rel}')
        man['inputs'][rel]=sha(path)
    dump(out/'manifest.json',man)
    runtime=json.loads((ROOT/'.tools/interconnect-runtime.json').read_text())
    folder=out/'native'
    folder.mkdir()
    shutil.copy(bb.OUT/'rover.fzz',folder)
    man['commands'].append(run_command(['docker','exec',runtime['fritzing']['container'],'dpkg-query','-W','fritzing','fritzing-parts','libqt5core5t64'],folder,'packages'))
    man['commands'].append(run_command([shutil.which('ngspice') or '/opt/homebrew/bin/ngspice','--version'],out,'ngspice-version'))
    man['commands'].append(run_command(runtime['fritzing']['cli']+['-svg','/work/'+str(root_out/'native')],folder,'fritzing'))
    audit=audit_export(folder/'rover.fzz',folder/'rover_breadboard.svg')
    dump(folder/'native-audit.json',audit)
    analog={}
    frames={}
    for name in elec.ANALOG:
        d=elec.solve(name,out/'analog'/name)
        frames[name]=d
        headers=(out/'analog'/name/'trace.dat').read_text().splitlines()[0].split()
        analog[name]={'columns':headers,'minimum':d.min(axis=0).tolist(),'maximum':d.max(axis=0).tolist(),'final':d[-1].tolist()}
        if name.startswith('reserve-'):
            analog[name]['first_loaded_cutoff_s']=float(d[d[:,2]<elec.settings()['cut'],0][0])
    outcomes={}
    timelines={}
    (out/'lifecycle').mkdir()
    for name in elec.LIFECYCLE:
        metrics,data=elec.lifecycle(name)
        finer,_=elec.lifecycle(name,.0025)
        metrics['step_sensitivity']=dict(dt_s=.0025,end=finer['end'],delta_load_j=finer['load_j']-metrics['load_j'],
                                         residual_j=finer['energy_error_j'])
        if metrics['end']!=finer['end'] or metrics['energy_error_j']>=.02 or finer['energy_error_j']>=.02:
            raise ValueError(f'{name} state or conservation disagreement')
        metrics['events']={key:[r['time_s'] for i,r in enumerate(data) if r[key] and (not i or not data[i-1][key])]
                           for key in ['pi_on','pending','event_clean','event_timeout','event_uvlo','shutdown_low']}
        metrics['cut_time_s']=next((r['time_s'] for i,r in enumerate(data) if i and not r['pi_on'] and data[i-1]['pi_on']),None)
        outcomes[name]=metrics
        timelines[name]=data
        s=io.StringIO()
        writer=csv.DictWriter(s,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
        (out/'lifecycle'/(name+'.csv.gz')).write_bytes(gzip.compress(s.getvalue().encode(),mtime=0))
    summary=dict(analog=analog,lifecycle=outcomes,settings=elec.settings(),qualification=elec.qualifications(),
                 service_sources=json.loads((bb.RUN/'service-source-injection.json').read_text()))
    dump(out/'cases.json',summary)
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    for n,color in [('rail-nominal','#176148'),('rail-low','#b15623'),('rail-dropout','#7b4565')]:
        d=frames[n];axes[0,0].plot(d[:,0]*1000,d[:,2],label=n[5:],color=color)
    axes[0,0].axhline(4.75,color='#222',linestyle=':',label='4.75 V limit')
    axes[0,0].set(title='Supply at Pi connector',xlabel='Time (ms)',ylabel='Voltage (V)',ylim=(-.2,5.5))
    for n in ['inrush-nominal','inrush-large','inrush-overload']:
        d=frames[n];axes[0,1].plot(d[:,0]*1000,d[:,2],label=n[7:])
    axes[0,1].axhline(elec.settings()['ilim'],color='#222',linestyle=':',label='Nominal current limit')
    axes[0,1].set(title='eFuse input current',xlabel='Time (ms)',ylabel='Current (A)')
    for n in ['reserve-fresh','reserve-aged']:
        d=frames[n];axes[1,0].plot(d[:,0],d[:,2],label=n[8:]+' bank')
    axes[1,0].axhline(elec.settings()['cut'],color='#222',linestyle=':',label='4.025 V loaded cutoff')
    axes[1,0].set(title='Continuous 6.03 W depletion trial',xlabel='Time (s)',ylabel='Loaded input (V)')
    for i,n in enumerate(['held-fresh','unheld','aged-timeout','main-healthy-esp-absent']):
        data=timelines[n]
        axes[1,1].step([r['time_s'] for r in data],[i+.55*r['pi_on'] for r in data],where='post',label=n)
    axes[1,1].set(title='Pi session after source or ESP loss',xlabel='Time (s)',ylabel='Pi ON above each baseline',
                   yticks=range(4),yticklabels=['Held, fresh','Unheld','Aged, no done','Main healthy'])
    axes[1,1].axvline(1,color='#555',linestyle=':',label='Fault at 1 s')
    for ax in axes.flat:
        ax.grid(axis='y',alpha=.22)
        if ax is not axes[1,1]:ax.legend(fontsize=8)
    fig.suptitle('Solar rover fixture | bounded electrical trials',fontsize=16)
    fig.savefig(out/'electrical-results.png',dpi=155)
    plt.close(fig)
    stop=frames['stop-held-rearm']
    fig,ax=plt.subplots(figsize=(10,5),layout='constrained')
    signals=[(2,'Actuator Q',3.3),(8,'Rearm clock',3.3),(9,'Async clear',3.3),(3,'ESP enable',3.3),
             (6,'GPIO9 permission',3.3),(7,'AON POR healthy',3.3),(1,'ESC energy pole',7.4)]
    for i,(col,label,scale) in enumerate(signals):
        ax.plot(stop[:,0]*1000,i+.60*stop[:,col]/scale,lw=1.65)
    ax.set(yticks=range(len(signals)),yticklabels=[label for _,label,_ in signals],xlabel='Time (ms)',
           title='Manual rearm held through reset and permission recovery')
    ax.grid(axis='y',alpha=.22)
    ax.text(.01,-.17,'Each digital trace rises from 0 to 3.3 V; the separate ESC supply rises from 0 to 7.38 V.',
            transform=ax.transAxes,fontsize=9)
    fig.savefig(out/'stop-rearm.png',dpi=155)
    plt.close(fig)
    # The native SVG is embedded literally for direct offline browsing. Every control uses the same exported geometries.
    model,parts,groups,edges=bb.plan()
    groups_for_part={name.split('.')[0]:g for g,pins in groups.items() for name in pins}
    funcs=[]
    for a in model['assemblies']:
        refs=[c for c in parts.values() if c['assembly']==a['id']]
        sheets=sorted({c['sheet'] for c in refs})
        related=sorted({groups_for_part[c['reference']] for c in refs if c['reference'] in groups_for_part}
                       |{c['physical_station'] for c in refs if c.get('physical_station') in groups})
        funcs.append(dict(name=a['function'],groups=related,sheets=sheets,interfaces=a['interfaces']))
    viewdata=dict(groups=sorted(groups)+['BB1','BB2'],ids=audit['part_ids'],edges=edges,functions=funcs,
                  cases=summary,pins=list(csv.DictReader((bb.OUT/'pin-index.csv').open())),
                  paths=bb.rows('interface-schedule'))
    html=(bb.OUT/'review-template.html').read_text().replace('__REVIEW_DATA__',json.dumps(viewdata).replace('</','<\\/'))
    svg=(folder/'rover_breadboard.svg').read_text()
    # HTML parsing folds unrecognized SVG attributes such as partID to lowercase.
    # Add a stable HTML data attribute on the embedded copy; the native export stays byte-for-byte original.
    svg=svg[svg.index('<svg '):].replace(' partID="',' data-part-id="')
    html=html.replace('__NATIVE_SVG__',svg)
    (out/'review.html').write_text(html)
    man['commands'].append(run_command(['node','tests/check_interconnect_fixture_view.mjs',str(root_out/'review.html')],out,'chrome-view-check'))
    man.update(finish_utc=stamp(),analog_cases=len(analog),lifecycle_cases=len(outcomes),native_instances=audit['checked_instances'])
    man['outputs']={str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p!=out/'manifest.json'}
    dump(out/'manifest.json',man)
    print(f"{audit['checked_wires']} native wires; {audit['checked_custom_pins']} pins; {len(analog)} SPICE, {len(outcomes)} lifecycle cases; {len(man['outputs'])} output hashes")


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    os.environ.setdefault('MPLCONFIGDIR','/private/tmp/afton72-mpl')
    run(args.out.resolve())
