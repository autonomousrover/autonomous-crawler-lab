import importlib.util
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if importlib.util.find_spec('experiments.mechanical_r2_study'):
    from experiments import mechanical_r2_study as study
else:
    study = None

class Frame(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(study, 'System frame and independent coverage are absent')
        self.d = study.frame_design(ROOT)

    def test_preserves_all_31_cassettes(self):
        d = self.d
        local = study.read(ROOT / study.LOCAL)
        self.assertEqual(set(local['stations']), set(d['placements']))
        for k, station in local['stations'].items():
            for key,p in station['instances'].items():
                new=d['instances'][k+'/'+key]
                if key.startswith(('TH101-tail','TH201-tail','TH301-tail')):
                    self.assertEqual(new['role'],'wire')
                    self.assertIn('branch_details',d)
                    continue
                if new.get('relocation'):
                    self.assertEqual(new['group'],'donor')
                    self.assertEqual(p['reference'],new['reference'])
                    continue
                if '-solder-' in key and p['role']=='solder':
                    self.assertEqual(new['parent'],'MAT046')
                    self.assertTrue(new['source'].startswith('Solder allowance around formed swage'))
                    continue
                self.assertEqual(p['size'], new['size'])
                point=study.transform_point(d,k,p['xyz'])
                if d['layers'][k]==0:
                    point[1]-=p['size'][1];point[2]-=p['size'][2]
                for a,b in zip(new['xyz'],point):self.assertAlmostEqual(a,b)

    def test_inverted_lower_deck_for_pack_exchange(self):
        d=self.d
        pack=d['instances']['battery/BT1']
        self.assertEqual(pack['xyz'][2],34)
        self.assertEqual(study.transform_direction(d,'battery',[1,-1,1]),[1,1,-1])
        self.assertEqual(d['instances']['frame/base']['layer'],-1)
        self.assertEqual(study.cad.bounds(d['instances']['frame/deck-0'])[0][2],2)

    def test_body_clearance_and_wall_allowance(self):
        self.assertEqual(study.installation_gaps(self.d, 3), [])

    def test_station_attachment_engagement(self):
        mounts=self.d['mounts']
        c=Counter(m['station'] for m in mounts)
        for k in self.d['placements']: self.assertEqual(2,c[k])
        for m in mounts:
            self.assertGreaterEqual(m['engagement_mm'],2.4-1e-6)
            self.assertGreater(m['projection_mm'],0)
            for k in ('screw','nut','seat','support'): self.assertIn(m[k],self.d['instances'])

    def test_one_selected_battery_and_independent_orphan_detection(self):
        d=self.d
        rows=study.inventory(d)
        pack=rows['BT1']
        self.assertEqual(pack['mpn'],'GEA352S60X6GT')
        self.assertEqual(pack['quantity'],1)
        del rows['BT1']
        del d['instances']['battery/BT1']
        c=study.coverage(d,rows,d['instances'])
        self.assertIn('BT1',c['missing_rows'])
        self.assertIn('battery/BT1',c['missing_native'])
        self.assertFalse(c['pass'])

    def test_frame_alone_fails_exterior_and_harness_coverage(self):
        d=self.d
        c=study.coverage(d,study.inventory(d),d['instances'])
        for k in ('PV1','AE1','MOD4','MECH1','W1301','W1201'):self.assertIn(k,c['unplaced'])
        self.assertFalse(c['pass'])


class PairChecks(unittest.TestCase):
    def test_sweep_line_matches_exhaustive(self):
        import random,itertools
        from experiments import mechanical_r2_system_cad as nc
        random.seed(87)
        boxes={}
        for i in range(50):
            low=[random.random()*3 for _ in range(3)]
            boxes[str(i)]=[low,[x+random.random() for x in low]]
        expected={frozenset((i,j)) for i,j in itertools.combinations(boxes,2)
                  if study.cad.intersects(boxes[i],boxes[j])}
        self.assertEqual({frozenset(p) for p in nc.candidates(boxes)},expected)

    def test_opening_tolerance_and_unfinished_pockets(self):
        from experiments import mechanical_r2_system_cad as nc
        result=nc.tolerance(study.frame_design(ROOT))
        self.assertFalse(result['pass'])
        self.assertLess(result['raw_min_pocket_af_mm'],5.5)

@unittest.skipUnless(importlib.util.find_spec('build123d'),'Native geometry requires hosted pinned toolchain')
class Native(unittest.TestCase):
    def setUp(self):
        from experiments import mechanical_r2_system_cad as nc
        self.nc=nc

    def test_bounded_pair_allows_only_its_own_volume(self):
        n=self.nc
        p=study.cad.primitive
        shapes={k:study.cad.native(p([x,0,0],[5,5,5])) for k,x in [('a',0),('b',4),('c',8)]}
        r=n.pairs(shapes,[dict(pair=['a','b'],region=p([4,0,0],[.5,5,5]))])
        self.assertFalse(r['pass'])
        self.assertEqual(len(r['collisions']),2)
        self.assertAlmostEqual(r['collisions'][0]['outside_mm3'],12.5)

    def test_mass_tensor_uses_true_solid_centre(self):
        shape=study.cad.native(study.cad.primitive([1,2,3],[2,4,6]))
        r=self.nc.properties(shape)
        self.assertEqual([round(v) for v in r['com_mm']],[2,4,6])
        self.assertAlmostEqual(r['central_inertia_mm5'][0][0],48*52/12)

    def test_motion_detects_mid_travel_barrier(self):
        shapes={k:study.cad.native(study.cad.primitive([0,0,z],[1,1,1])) for k,z in [('a',0),('b',7)]}
        r=self.nc.travel(shapes,['a'],['b'],20)
        self.assertFalse(r['pass'])
        self.assertEqual(r['obstacles'][0]['pair'],['a','b'])

    def test_support_and_seating_from_native_solids(self):
        d={'instances':{},'mounts':[],'contacts':[]}
        p=study.cad.primitive
        u=study.place(d,'upper',p([-5,-5,8],[10,10,3],holes=[[5,5,4.2]]),'tray',0)
        l=study.place(d,'lower',p([-5,-5,0],[10,10,8]),'frame',0)
        study.fasten(d,'s','tray',0,[0,0],8,3,u,l)
        shapes={k:study.cad.native(p) for k,p in d['instances'].items()}
        self.assertTrue(self.nc.pairs(shapes,d['contacts'])['pass'])
        self.assertTrue(self.nc.seats(d,shapes)['pass'])
        shapes['lower']=shapes['lower'].translate((0,0,-.3))
        self.assertFalse(self.nc.seats(d,shapes)['pass'])

    def test_independent_step_identity_and_interference_recheck(self):
        from tempfile import TemporaryDirectory
        import build123d as b
        shapes={k:study.cad.native(study.cad.primitive([x,0,0],[1,1,1])) for k,x in [('a',1),('b',4)]}
        with TemporaryDirectory() as td:
            path=Path(td)/'model.step'
            b.export_step(b.Compound(children=list(shapes.values())),path)
            self.assertTrue(self.nc.reimport(path,shapes,[],[])['pass'])
            shapes['a']=shapes['a'].translate((1,0,0))
            self.assertFalse(self.nc.reimport(path,shapes,[],[])['pass'])


class IndependentPopulation(unittest.TestCase):
    def test_deleting_candidate_expectations_too_does_not_erase_original(self):
        d=study.frame_design(ROOT)
        rows=study.inventory(d)
        rows['U201']['quantity']=99
        rows['J1103']['included_in']=None
        del rows['U101'];del d['instances']['PCB2/U101']
        d['required_refs'].remove('U101')
        d['required_native'].remove('PCB2/U101')
        d['baseline']=[r for r in d['baseline'] if r['reference']!='U101']
        d['local']['crosswalk'].pop('U101')
        check=study.runtime_coverage(ROOT,d,rows,d['instances'])
        self.assertFalse(check['pass'])
        self.assertIn('U101',check['missing_rows'])
        self.assertIn('PCB2/U101',check['missing_native'])
        self.assertIn('U201',check['quantity_errors'])
        self.assertIn('J1103',check['parent_errors'])
