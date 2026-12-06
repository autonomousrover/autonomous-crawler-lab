"""Replay only the bore identity comparison on the preserved 053 JSON input."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import unittest

from experiments import mechanical_r2_population as pop
from experiments.mechanical_r2_routing import subpath

ROOT=Path(__file__).resolve().parents[1]
FREEZE='configs/mechanical-r2/system-placement-053-freeze.json'

def differences(a,b,field=()):
    if type(a) is type(b) and isinstance(a,list) and len(a)==len(b):
        for i,(u,v) in enumerate(zip(a,b)):yield from differences(u,v,(*field,i))
    elif type(a) is type(b) and isinstance(a,dict) and a.keys()==b.keys():
        for k in a:yield from differences(a[k],b[k],(*field,k))
    elif a!=b or type(a) is not type(b):
        row=dict(field=list(field),frozen=a,recomputed=b)
        if type(a) is float and type(b) is float:
            row.update(frozen_hex=a.hex(),recomputed_hex=b.hex(),delta=b-a,
                       ulp_delta=(b-a)/math.ulp(a))
        yield row

def report(root):
    files={name:(root/name).read_bytes()for name in (FREEZE,pop.GUIDES)}
    parts=json.loads(files[FREEZE])['instances']
    plan=json.loads(files[pop.GUIDES])
    checks=pop.guide_errors(plan,parts,parts)
    rows=[];summary={};n=0;derived=0
    for parent,p in parts.items():
        for tree in p.get('integral_guides',[]):
            key=tree['id']
            for i,(frozen,src) in enumerate(zip(tree['bores'],plan['bores'].get(key,[]),strict=True)):
                wire,section,relief,*extent=src
                segment=parts[wire]['path'][section]
                path=subpath([segment],*extent) if extent else [segment]
                expected=dict(wire=wire,section=section,extent=extent,source_segment=segment,
                              diameter_mm=parts[wire]['od_mm']+2*relief,path=path)
                derived+=bool(extent)
                n+=1
                for change in differences(frozen,expected):
                    field=change['field']
                    group='.'.join(map(str,field[:1]))
                    if field[:1]==['path'] and len(field)==4:
                        group+='.'+['start_mm','unit_tangent','end_mm'][field[2]]
                    acc=summary.setdefault(group,dict(count=0,max_abs_delta=0.,max_abs_ulp=0.))
                    acc['count']+=1
                    acc['max_abs_delta']=max(acc['max_abs_delta'],abs(change.get('delta',0)))
                    acc['max_abs_ulp']=max(acc['max_abs_ulp'],abs(change.get('ulp_delta',0)))
                    rows.append(dict(parent=parent,id=key,bore_index=i,wire=wire,section=section,
                                     extent=extent,**change))
    return dict(scope='Pure descriptor comparison of preserved 053 JSON. No assembly or study execution.',
                platform=platform.platform(),libc=platform.libc_ver(),python=platform.python_version(),
                hashes={k:hashlib.sha256(v).hexdigest()for k,v in files.items()},total=n,
                derived=derived,summary=summary,guide_ids=sorted({r['id']for r in rows}),
                differences=rows,audit_errors=checks)

class FrozenBoreDiagnostic(unittest.TestCase):
    def test_preserved_descriptor(self):
        result=report(ROOT)
        if os.environ.get('MECHANICAL_R2_WRITE_DIAGNOSTIC')=='1' or os.environ.get('MECHANICAL_R2_REQUIRE_NATIVE')=='1':
            folder=ROOT/'.tools/mechanical-r2-runner'
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'frozen-bore-diagnostic.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        info={k:v for k,v in result.items() if k not in ('differences','audit_errors')}
        print('Frozen bore diagnostic '+json.dumps(info,sort_keys=True),flush=True)
        self.assertFalse(result['audit_errors'],info)
