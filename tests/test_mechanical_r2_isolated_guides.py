"""Profile individual bored parents at a synthetic origin using a gauge.

The standalone part is constructed with its source dimensions. A synthetic
cylinder slides out of one mounting bore. A second, oversize cylinder tests
the negative. The comparisons preserve the original sampling interval by
using the original bounds for both the full and clipped native operands.
No neighboring rover parts, registered assemblies or service cases are run.
"""
from pathlib import Path
from time import perf_counter
import hashlib
import importlib.util
import json
import os
import unittest
from experiments import mechanical_r2_routing_support as rs, mechanical_r2_ligaments as lg
from experiments import mechanical_r2_study as st
from experiments import mechanical_r2_system_cad as nc

ROOT=Path(__file__).resolve().parents[1]
GAUGES={
    'frame/deck-0':'frame/battery-0-screw',
    'frame/deck-1':'frame/J1500-0-screw',
    'frame/deck-2':'frame/PCB5-0-screw',
}
SCOPE='Single source-derived printed parts at a synthetic origin and cylindrical test gauges. No installed assembly or registered fit cases.'

def gauge_record(rec,mount,diameter):
    dx,dy,dz=rec['xyz']
    x,y=mount['axis_mm']
    z=min(mount['tip_mm'],mount['seat_z_mm'])
    return st.cad.round_at(x-dx,y-dy,z-dz,diameter,10),18*mount.get('axis_sign',1)

def trial(rec,mount,diameter,shape):
    p,distance=gauge_record(rec,mount,diameter)
    gauge=st.cad.native(p)
    shapes=dict(parent=shape,gauge=gauge)
    boxes={k:nc.bounds(s) for k,s in shapes.items()}
    traces=[[],[]]
    def motion(clip):
        return nc.travel(shapes,['gauge'],['parent'],distance,boxes,clip_heavy=clip,trace=traces[int(clip)])
    start=perf_counter()
    full=motion(False)
    direct_s=perf_counter()-start
    start=perf_counter()
    clipped=motion(True)
    clipped_s=perf_counter()-start
    ok=(full['pass']==clipped['pass']==(diameter<3.5) and
        full['samples']==clipped['samples'] and
        all(a[:3]==b[:3] and abs(a[3]-b[3])<1e-6 for a,b in zip(*traces)))
    # Check the gauge saw the same sampled obstruction, including volume.
    if not full['pass'] and not clipped['pass']:
        a=full['obstacles'][0]
        b=clipped['obstacles'][0]
        ok=ok and a['travel_mm']==b['travel_mm'] and abs(a['outside_mm3']-b['outside_mm3'])<1e-6
    return dict(diameter_mm=diameter,movement_mm=distance,full=full,clipped=clipped,
                direct_seconds=direct_s,clipped_seconds=clipped_s,**{'pass':ok})

class IsolatedGuides(unittest.TestCase):
    def test_signed_gauge_relative_to_parent_datum(self):
        rec=dict(xyz=[10,20,30])
        m=dict(axis_mm=[22,36],tip_mm=47,seat_z_mm=37,axis_sign=-1)
        p,d=gauge_record(rec,m,3)
        self.assertEqual(p['xyz'],[10.5,14.5,7])
        self.assertEqual(d,-18)

    @unittest.skipUnless(importlib.util.find_spec('build123d'),'Pinned native toolchain required')
    def test_bored_parent_fixtures(self):
        d=st.design(ROOT)
        mounts={m['screw']:m for m in d['mounts']}
        parts=[(k,p) for k,p in d['instances'].items()if p.get('integral_guides')]
        rows=[]
        for k,p in sorted(parts,key=lambda kv:-len(kv[1]['integral_guides'])):
            row=dict(source_id=k,sha256=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                     guide_count=len(p['integral_guides']),trials=[])
            start=perf_counter()
            try:
                shape=rs.isolated_parent_fixture(p)
                row.update(build_seconds=perf_counter()-start,valid=shape.is_valid,
                           solid_count=len(shape.solids()),volume_mm3=shape.volume)
                # Source geometry remains an individual part at its synthetic
                # origin. Each witness is translated to the same coordinates.
                t0=perf_counter()
                bad=[]
                for v in p['integral_guides']:
                    check=lg.one(v,d['instances'],shape,offset=p['xyz'])
                    if not check['pass']:bad.append(check)
                row.update(core_failures=bad,core_seconds=perf_counter()-t0,diameter_mm=lg.DIAMETER)
                if k in GAUGES:
                    for diam in [3,4]:
                        row['trials'].append(trial(p,mounts[GAUGES[k]],diam,shape))
                row['pass']=bool(not bad and shape.is_valid and row['solid_count']==1 and all(t['pass'] for t in row['trials']))
                del shape
            except Exception as e:
                row.update(error=str(e))
                row['pass']=False
            row['seconds']=perf_counter()-start
            print('Isolated guide parent',k,row['guide_count'],row['seconds'],'s',row['pass'],flush=True)
            rows.append(row)
        bad=[r for r in rows if not r['pass']]
        result=dict(scope=SCOPE,origin_mm=[0,0,0],parents=rows,failures=bad)
        if os.environ.get('MECHANICAL_R2_REQUIRE_NATIVE')=='1':
            folder=ROOT/'.tools/mechanical-r2-runner'
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'isolated-guides.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
        self.assertFalse(set(GAUGES)-{k for k,p in parts})
        self.maxDiff=None
        self.assertEqual(bad,[])

class ClippedTravel(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('build123d'),'Pinned native toolchain required')
    def test_clip_keeps_sample_interval_and_thin_obstruction(self):
        # Multiple moving solids require both group and member windows. The
        # first is blocked by 0.01 mm of transverse overlap halfway
        # through travel. The second stays clear. Test all signed axes.
        import itertools
        for axis,sign in itertools.product(range(3),(-1,1)):
            coord=[6.,3.,6.]
            a=st.cad.primitive(coord,[1.,1.,1.])
            b=st.cad.primitive([10.,6.,10.],[1.,1.,1.])
            loc=list(coord)
            loc[axis]+=3*sign
            loc[(axis+1)%3]+=.99
            width=[2.,2.,2.]
            width[axis]=.4
            width[(axis+1)%3]=10.
            stop=st.cad.primitive(loc,width)
            cases={k:st.cad.native(q)for k,q in [('a',a),('b',b),('stop',stop)]}
            cases['stop'].retention_ribs={'fixture':None}
            a_trace=[];b_trace=[]
            direct=nc.travel(cases,['a','b'],['stop'],sign*5.,axis=axis,clip_heavy=False,trace=a_trace)
            cut=nc.travel(cases,['a','b'],['stop'],sign*5.,axis=axis,trace=b_trace)
            self.assertEqual([r[:3]for r in a_trace],[r[:3]for r in b_trace])
            for a,b in zip(a_trace,b_trace):self.assertAlmostEqual(a[-1],b[-1])
            self.assertFalse(direct['pass'])
            self.assertFalse(cut['pass'])
            self.assertEqual(cut['samples'],direct['samples'])
            self.assertEqual(cut['clipped_fixed_count'],1)
            self.assertEqual([r['pair']for r in cut['obstacles']],[['a','stop']])
            self.assertEqual(cut['obstacles'][0]['travel_mm'],direct['obstacles'][0]['travel_mm'])
            self.assertAlmostEqual(cut['obstacles'][0]['outside_mm3'],direct['obstacles'][0]['outside_mm3'])

    def test_clip_window_contains_every_translated_bound_with_pad(self):
        import itertools
        p=[[-2,4,0],[4,7,1]]
        for axis,sign in itertools.product(range(3),(-1,1)):
            delta=[0,0,0];delta[axis]=sign*5
            a,b=st.cad.bounds(nc.sweep_window(st.cad.travel_bounds(p,delta)))
            for n in range(21):
                for i in range(3):
                    self.assertGreaterEqual(p[0][i]+delta[i]*n/20-a[i],.01-1e-9)
                    self.assertGreaterEqual(b[i]-(p[1][i]+delta[i]*n/20),.01-1e-9)
