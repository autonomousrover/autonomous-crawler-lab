import unittest,importlib.util,math
from pathlib import Path
from experiments import mechanical_r2_routing as r

class Retention053(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from experiments import mechanical_r2_study as st
        cls.d=st.design(Path(__file__).resolve().parents[1])

    def test_receiver_corner_clearance(self):
        wing=self.d['instances']['wing/ESC-plug-wing']
        cuts=[p for p in wing['cuts'] if p['kind']=='box']
        self.assertTrue(any(p['xyz'][0]<=18.5 and p['xyz'][1]<0 and p['size'][1]>=1.4 for p in cuts))

    def test_intermediate_spans_and_single_procurement(self):
        m=self.d['routing']
        self.assertIn('retention',m)
        h=m['retention']
        self.assertTrue(h['coverage']['pass'])
        self.assertEqual(len(h['spans']),176)
        self.assertTrue(all(v['max_span_mm']<=v['limit_mm']+1e-6 for v in h['spans'].values()))
        purchase=self.d['inventory']['custom/301-8OZ']
        self.assertEqual(set(purchase['instances']),set(h['bonds']))
        self.assertEqual(purchase['procurement_quantity'],1)
        self.assertLess(purchase['gross_mass_g'],purchase['package_mass_g'])

    def test_missing_support_is_not_a_valid_span(self):
        import copy
        from experiments import mechanical_r2_routing_support as rs
        d=copy.deepcopy(self.d)
        key=next(iter(d['routing']['retention']['bonds']))
        d['instances'].pop(key)
        self.assertFalse(rs.coverage(d,d['instances'])['pass'])

    def test_curved_beam_solver_straight_reference(self):
        from experiments import mechanical_r2_routing_support as rs
        if not importlib.util.find_spec('numpy'):self.skipTest('NumPy used in hosted structural screen')
        length=60.
        result=rs.clamped_response([[[0,0,0],[1,0,0],[length,0,0]]],100.,.006,.2)
        q=.006*.00980665
        expected=q*length**4/(384*100)+q*length**2/(8*1000)
        self.assertAlmostEqual(result['deflection_mm']/expected,1,places=3)
        for force in result['reactions_n']:self.assertAlmostEqual(force,q*length/2)
        for m in result['moments_n_mm']:self.assertAlmostEqual(m,q*length**2/12,places=5)

    def test_unrelated_apertures_are_distinct_from_tacked_eyes(self):
        from experiments import mechanical_r2_routing_support as rs
        h=self.d['routing']['retention'];visited=set()
        for tree in h['trees'].values():
            held={q['wire']for q in tree['wire_seats']}
            for bore in tree['bores']:
                k=bore['wire'];r0=(bore['diameter_mm']-self.d['instances'][k]['od_mm'])/2
                if k not in held:
                    self.assertGreaterEqual(r0-rs.RELIEF_FINISH,.7)
                    visited.add('unrelated')
                elif abs(r0-rs.EYE)<1e-7:visited.add('held')
                else:visited.add('remote')
        self.assertEqual(visited,{'held','remote','unrelated'})
        self.assertGreaterEqual(rs.INCIDENTAL_MARGIN,.5)

    def test_floor_split_retains_both_main_leads(self):
        h=self.d['routing']['retention']
        for k in ('harness/pack/main/0','harness/pack/main/1'):
            self.assertLess(h['spans'][k]['max_span_mm'],65)
            self.assertEqual(h['spans'][k]['sites'][1][1],'split battery guide')
        self.assertEqual(h['split']['halves'],['frame/base','frame/deck-0'])

@unittest.skipUnless(importlib.util.find_spec('build123d'),'Requires pinned native stack')
class RetentionNative053(unittest.TestCase):
    def test_synthetic_cast_captures_wire_and_contacts_root(self):
        from experiments import mechanical_r2_routing_support as rs
        import build123d as b
        rec=dict(path=[[[0,0,0],[1,0,0],[10,0,0]]],od_mm=1.6)
        wire=r.tube(rec)
        post=rs.cast([dict(low=[4,-2,-6],high=[6,2,2])],wire.solids())
        self.assertEqual(len(post.solids()),1)
        self.assertAlmostEqual(post.volume,64-2*math.pi*.8**2,places=5)
        self.assertTrue(rs.section_retained(post,rec,5)['pass'])
        self.assertFalse(rs.section_retained(post.translate((3,0,0)),rec,5)['pass'])
        base=b.Solid.make_box(10,5,1).translate((0,-2.5,-7))
        shape=dict(low=[4,-2,-6],high=[6,2,2],axis=2,sign=-1)
        self.assertTrue(rs.bond_test(post,base,shape)['pass'])
        self.assertFalse(rs.bond_test(post,base.translate((0,0,-.1)),shape)['pass'])

    def test_loaded_jacket_hits_neighbor_despite_nominal_gap(self):
        from experiments import mechanical_r2_routing_support as rs
        import build123d as b
        rec=dict(path=[[[0,0,0],[1,0,0],[10,0,0]]],od_mm=1.6)
        blocker=b.Solid.make_box(1,1,1).translate((4,.85,-.5))
        sh=dict(w=r.tube(rec),block=blocker)
        self.assertTrue(rs.motion_pairs(sh,dict(w=r.tube(dict(rec,od_mm=1.68))),set(),[])['pass'])
        self.assertFalse(rs.motion_pairs(sh,dict(w=r.tube(dict(rec,od_mm=1.8))),set(),[])['pass'])


    def test_root_features_on_synthetic_planar_plates(self):
        # These are separately translated rib coupons. No project frame, installed
        # wire solids, assembly, supplier STEP or registered case is constructed.
        from experiments import mechanical_r2_study as st,mechanical_r2_routing_support as rs
        import build123d as b
        d=st.design(Path(__file__).resolve().parents[1])
        errors=[]
        for k,rec in d['routing']['retention']['trees'].items():
            q=rec['blocks'][0];axis=q['axis'];sign=q['sign']
            datum=list(q['low'])
            datum[axis]=q['high' if sign>0 else 'low'][axis]
            shift=lambda p:r.sub(p,datum)
            pa=lambda points:[[shift(a),t,shift(z)]for a,t,z in points]
            bars=[dict(id=v['id'],low=shift(v['low']),high=shift(v['high']))for v in rec['blocks']]
            a=list(bars[0]['low']);dims=r.sub(q['high'],q['low'])
            a[axis]=0 if sign>0 else -1
            dims[axis]=1.
            base=b.Solid.make_box(*dims).translate(tuple(a))
            try:
                cutters=[r.segment_solid(r.arc(sec),v['diameter_mm'])for v in rec['bores']for sec in pa(v['path'])]
                rib=rs.cast(bars,cutters)
                one=rs.integrated(base,[rib])
                if not one.is_valid or len(one.solids())!=1:errors.append((k,'invalid'))
                for v in rec['wire_seats']:
                    p=d['instances'][v['wire']]
                    if not rs.section_retained(rib,dict(od_mm=p['od_mm'],path=pa(p['path'])),v['at'])['pass']:
                        errors.append((k,v['bond']))
            except Exception as e:errors.append((k,str(e)))
        self.assertEqual(errors,[])

    def test_boring_through_a_root_rejects_both_disconnected_pieces(self):
        from experiments import mechanical_r2_routing_support as rs
        import build123d as b
        blank=dict(id='severed-test-91',low=[0,0,0],high=[2,2,10])
        slot=b.Solid.make_box(3,3,1).translate((-.5,-.5,3))
        with self.assertRaisesRegex(ValueError,r'severed-test-91.*volumes_mm3'):
            rs.cast([blank],[slot])

    def test_disconnected_extension_is_rejected(self):
        from experiments import mechanical_r2_routing_support as rs
        import build123d as b
        plate=b.Solid.make_box(1,1,1)
        with self.assertRaises(ValueError):rs.integrated(plate,[plate.translate((0,0,2))])

@unittest.skipUnless(importlib.util.find_spec('scipy'),'Requires pinned numerical stack')
class ElasticFixtures(unittest.TestCase):
    def test_static_balance_and_straight_beam_analytic_peak(self):
        from experiments import mechanical_r2_routing_support as rs
        k='synthetic'
        span=dict(stiffness_n_mm2=100.,line_mass_g_mm=.006,sites=[[0,None],[60,None]])
        d=dict(instances={k:dict(path=[[[0,0,0],[1,0,0],[60,0,0]]])},
               routing=dict(retention=dict(trees={},spans={k:span})))
        m=rs.elastic_network(d,1.)
        self.assertLess(m['force_balance_n'],1e-7)
        self.assertLess(m['residual_n'],1e-7)
        q=.006*.00980665
        expected=q*60**4/(384*100)+q*60**2/(8*1000)
        self.assertAlmostEqual(m['sections'][k][0]/expected,1.,places=3)

    def test_rolling_restraint_cannot_replace_bond(self):
        from experiments import mechanical_r2_routing_support as rs
        path=[[[0,0,0],[1,0,0],[60,0,0]],[[60,0,0],[1,0,0],[80,20,0]]]
        g,p,_,_=rs.pin_response(path,[45],100,.006,[.14])
        clamped=rs.clamped_response(r.subpath(path,0,45),100,.006)
        self.assertGreater(max(g+p),.13)
        self.assertLess(clamped['deflection_mm'],.01)

