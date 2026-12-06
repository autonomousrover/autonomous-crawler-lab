"""Actual installed child ownership regressions; no assembly or registered run."""
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch
import importlib.util
import json
from pathlib import Path
import unittest

from experiments import mechanical_r2_routing as r
from experiments import mechanical_r2_routing_support as rs

NATIVE=importlib.util.find_spec('build123d')
ROOT=Path(__file__).resolve().parents[1]


class JacketBoundary(unittest.TestCase):
    """Native query substitutes exercise caller ownership and failure contracts."""
    def setUp(self):
        self.wire=dict(od_mm=1.6,path=[[[0,0,0],[1,0,0],[5,0,0]],[[5,0,0],[1,0,0],[12,0,0]]])
        self.material=SimpleNamespace(is_valid=True,revision=0)
        self.children=[SimpleNamespace(is_valid=True,index=i,revision=0)for i in range(2)]
        self.probes=[];self.calls=[];self.per_sector_deficit=0.;self.failure=None;self.mutate=False
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(rs,'_jacket_children',return_value=self.children))
        self.stack.enter_context(patch.object(rs,'state',side_effect=lambda q:(id(q),q.revision)))
        def interval(v,a,b,od,inner=0.,offset=rs.ZERO):
            q=SimpleNamespace(wrapped=None,revision=0,index=0 if v['a'][0]==0 else 1,
                volume=__import__('math').pi*(b-a)*(od*od-inner*inner)/4,
                outer=(od==1.6),shell=inner>0)
            q.wrapped=q;self.probes.append(q);return q
        self.stack.enter_context(patch.object(rs,'interval_solid',side_effect=interval))
        self.stack.enter_context(patch.object(rs,'checked_volume',side_effect=lambda q:q.volume))
        def query(probe,child,operation):
            self.calls.append((probe.index,child.index,operation))
            if self.failure:raise RuntimeError(self.failure)
            if self.mutate:child.revision+=1
            if operation=='cut':return self.per_sector_deficit
            if child.index!=probe.index:return 0.
            return probe.volume-(self.per_sector_deficit if probe.outer else 0.)
        self.stack.enter_context(patch.object(rs,'boolean_volume',side_effect=query))

    def test_source_owned_queries_never_choose_the_neighbor(self):
        result=rs.jacket_engaged(self.material,self.wire,5.,detail=True)
        self.assertTrue(result['pass'],result)
        self.assertEqual([v['source_index']for v in result['ownership']['sectors']],[0,1])
        self.assertTrue(all(source==child for source,child,operation in self.calls))
        self.assertEqual([child for source,child,op in self.calls if op=='common'],[0,0,1,1])

    def test_sum_of_small_sector_deficits_must_meet_original_total_limit(self):
        self.per_sector_deficit=.75*rs.VOLUME_TOL
        result=rs.jacket_engaged(self.material,self.wire,5.,detail=True)
        self.assertFalse(result['pass'],result)
        self.assertGreater(result['missing_mm3'],rs.VOLUME_TOL)
        self.assertEqual(result['volume_tolerance_mm3'],1e-7)

    def test_native_query_errors_and_operand_mutations_fail_closed(self):
        self.failure='native query failed'
        result=rs.jacket_engaged(self.material,self.wire,5.,detail=True)
        self.assertFalse(result['pass'],result)
        self.assertTrue(any('native query failed'in error['reason']for error in result['errors']))
        self.assertTrue(all(source==child for source,child,op in self.calls))
        self.failure=None;self.mutate=True
        result=rs.jacket_engaged(self.material,self.wire,5.,detail=True)
        self.assertFalse(result['pass'],result)
        self.assertFalse(result['ownership']['children_unchanged'])


@unittest.skipUnless(NATIVE,'Pinned native toolchain required')
class JacketOwnership(unittest.TestCase):
    def test_actual_source_join_uses_both_owning_children(self):
        # This exact source site failed against its whole installed Compound.
        from tests.test_mechanical_r2_query_frames import source
        d,meta=source();wire=d['instances']['harness/cut-144']
        seat=next(s for t in d['routing']['retention']['trees'].values()
            for s in t['wire_seats']if s['bond']=='tack/cut-144-0')
        installed=r.tube(wire);before=rs.state(installed)
        result=rs.jacket_engaged(installed,wire,seat['at'],detail=True)
        self.assertTrue(result['pass'],result)
        self.assertEqual(len(result['ownership']['sectors']),2)
        indices=[v['source_index']for v in result['ownership']['sectors']]
        self.assertEqual(indices,[indices[0],indices[0]+1])
        self.assertTrue(result['ownership']['source_unchanged'])
        self.assertEqual(rs.state(installed),before)
        if __import__('os').environ.get('MECHANICAL_R2_REQUIRE_NATIVE')=='1':
            folder=ROOT/'.tools/mechanical-r2-runner';folder.mkdir(parents=True,exist_ok=True)
            (folder/'jacket-owning-child.json').write_text(json.dumps(dict(meta,bond=seat['bond'],result=result),indent=2,sort_keys=True,allow_nan=False)+'\n')

    def test_wrong_order_duplicate_and_removed_actual_children_fail(self):
        import build123d as b
        from OCP.TopoDS import TopoDS_Iterator
        # Distinct straight pieces make using the wrong source index observable.
        wire=dict(id='diagnostic/owned-seam',od_mm=1.6,path=[
            [[156,78,92],[1,0,0],[161,78,92]],
            [[161,78,92],[1,0,0],[168,78,92]]])
        original=r.tube(wire);iterator=TopoDS_Iterator(original.wrapped,True,True)
        members=[]
        while iterator.More():
            members.append(b.Compound.cast(iterator.Value()));iterator.Next()
        good=rs.jacket_engaged(original,wire,5.,detail=True)
        self.assertTrue(good['pass'],good)
        for name,bad in [
            ('reordered',b.Compound(children=list(reversed(members)))),
            ('duplicated',b.Compound(children=[members[0],members[0]])),
            ('removed',b.Compound(children=members[:1])),
            ('extra',b.Compound(children=[*members,b.Solid.make_box(1,1,1)]))]:
            with self.subTest(name=name):
                before=rs.state(bad)
                result=rs.jacket_engaged(bad,wire,5.,detail=True)
                self.assertFalse(result['pass'],result)
                self.assertEqual(rs.state(bad),before)
                self.assertTrue(result['ownership']['source_unchanged'])
        # A source path reorder is equally disallowed: no neighbor fallback.
        before=rs.state(original)
        result=rs.jacket_engaged(original,dict(wire,path=list(reversed(wire['path']))),5.,detail=True)
        self.assertFalse(result['pass'],result)
        self.assertEqual(rs.state(original),before)
