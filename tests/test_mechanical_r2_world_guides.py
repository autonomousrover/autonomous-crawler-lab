"""Individual 054 guide posts in their original numerical coordinate frame.

Each trial constructs only one post and its original bore tools. The first
pass shares cutter tools in original order, as the failed cast did. An
invalid cast is retried in isolation at the original and parent datums.
No assembly, service check, loads or registered study is constructed.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from time import perf_counter
import unittest

from experiments import mechanical_r2_routing_support as rs, mechanical_r2_boolean as bo
from experiments import mechanical_r2_routing as r

ROOT=Path(__file__).resolve().parents[1]
FREEZE='configs/mechanical-r2/system-placement-054-freeze.json'
NATIVE=importlib.util.find_spec('build123d')
SCOPE='Standalone guide casts from 054 source. Original world coordinates, fresh tools and parent-relative coordinates. No assembled CAD or study.'

def save(name,value):
    if os.environ.get('MECHANICAL_R2_REQUIRE_NATIVE')=='1':
        folder=ROOT/'.tools/mechanical-r2-runner'
        folder.mkdir(parents=True,exist_ok=True)
        (folder/name).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')

def source():
    raw=(ROOT/FREEZE).read_bytes()
    d=json.loads(raw)
    return d,d['routing']['retention']['trees'],hashlib.sha256(raw).hexdigest()

def params(rec,offset,cache):
    blocks=[dict(b,low=r.sub(b['low'],offset),high=r.sub(b['high'],offset))for b in rec['blocks']]
    cutters=[]
    for b in rec['bores']:
        key=(b['wire'],b['section'],b['diameter_mm'],*b['extent'])
        if key not in cache:cache[key]=rs.bore_solid(b,offset)
        cutters.append(cache[key])
    return blocks,cutters

def binary(q):
    from build123d.persistence import serialize_shape
    return hashlib.sha256(serialize_shape(q.wrapped)).hexdigest()

def details(q):
    from experiments.mechanical_r2_system_cad import bounds
    return dict(valid=q.is_valid,pieces=[dict(valid=v.is_valid,mm3=v.volume,bounds=bounds(v)) for v in q.solids()])

def diagnose(rec,offset):
    import build123d as b
    blocks,tools=params(rec,offset,{})
    boxes=[b.Solid.make_box(*r.sub(p['high'],p['low'])).translate(tuple(p['low'])) for p in blocks]
    base=bo.fuse(boxes[0],*boxes[1:]) if len(boxes)>1 else boxes[0]
    row=dict(datum=offset,base=details(base),tools=[details(v)for v in tools])
    before=list(map(binary,[base,*tools]))
    cut=b.Compound.cast(bo.raw('cut',base,*tools))
    row['unchanged']=before==list(map(binary,[base,*tools]))
    row['cut']=details(cut)
    row['invalid_faces']=[i for i,v in enumerate(cut.faces()) if not v.is_valid]
    row['invalid_edges']=[i for i,v in enumerate(cut.edges()) if not v.is_valid]
    if not cut.is_valid:
        # Identify a minimal failing prefix and whether each cutter alone is valid.
        row['prefix_valid']=[b.Compound.cast(bo.raw('cut',base,*tools[:n])).is_valid for n in range(1,len(tools)+1)]
        row['alone_valid']=[b.Compound.cast(bo.raw('cut',base,v)).is_valid for v in tools]
    else:
        row['translated']=details(cut.translate(tuple(offset)))
    return row

@unittest.skipUnless(NATIVE,'Pinned native toolchain required')
class WorldGuideDiagnostic(unittest.TestCase):
    def test_individual_original_post_constructions(self):
        d,trees,digest=source()
        cache={};rows=[]
        start=perf_counter()
        for key,rec in trees.items():
            parent=rec['anchor']
            row=dict(id=key,parent=parent,blocks=[b['id'] for b in rec['blocks']],bores=len(rec['bores']))
            rows.append(row)
            try:
                blocks,tools=params(rec,rs.ZERO,cache)
                post=rs.cast(blocks,tools)
                row['valid']=post.is_valid
                row['volume_mm3']=post.volume
                row['pass']=bool(post.is_valid and len(post.solids())==1)
            except Exception as e:
                row.update(error=repr(e),source=rec,**{'pass':False})
                for name,offset in [('fresh_world',rs.ZERO),('fresh_parent',d['instances'][parent]['xyz'])]:
                    try:row[name]=diagnose(rec,offset)
                    except Exception as exc:row[name]=dict(error=repr(exc))
                print('Failed standalone guide',key,parent,repr(e),flush=True)
        failures=[r['id'] for r in rows if not r['pass']]
        out=dict(scope=SCOPE,sha256=digest,freeze=FREEZE,results=rows,failures=failures,
                 compiled=len(cache),seconds=perf_counter()-start)
        save('world-guide-diagnostic.json',out)
        self.assertEqual(len(rows),465)
        self.assertEqual(failures,[])
