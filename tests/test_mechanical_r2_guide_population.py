"""Independent source checks for integral harness guides and their tacks."""
from pathlib import Path
import unittest
from copy import deepcopy
from experiments import mechanical_r2_population as pop
from experiments import mechanical_r2_features as ft
from experiments import mechanical_r2_study as st

ROOT=Path(__file__).resolve().parents[1]

class GuidePopulation(unittest.TestCase):
    def setUp(self):
        block=dict(id='retainer/9',base='rail',tree='retainer/9',low=[1,2,3],high=[5,6,12],axis=2,sign=1)
        self.plan=dict(blocks=[block],sites={'harness/A':[[24.5,'retainer/9']]})
        self.tree=dict(id='retainer/9',blocks=[deepcopy(block)],anchor='rail',wire_seats=[dict(wire='harness/A',at=24.5,bond='tack/A-0',branch='retainer/9')])
        self.parts=dict(rail={'integral_guides':[self.tree]},**{'tack/A-0':dict(kind='tack',role='adhesive',wire='harness/A',retainer='retainer/9'),'harness/A':{}})

    def test_sourced_sites_determine_kit_and_member_population(self):
        r=pop.tack_row(self.plan)
        self.assertEqual(r['mpn'],'301/8OZ')
        self.assertEqual(r['instances'],['tack/A-0'])
        self.assertEqual(r['quantity'],1)
        self.assertEqual(r['procurement_quantity'],1)
        self.assertEqual(r['procurement_unit'],'8 oz two-component kit')

    def test_missing_misplaced_or_duplicate_guide(self):
        def check():return pop.guide_errors(self.plan,self.parts,self.parts)
        self.assertEqual(check(),[])
        self.parts['rail']['integral_guides']=[]
        self.assertTrue(check())
        self.parts['rail']['integral_guides']=[self.tree,self.tree]
        self.assertTrue(check())
        self.parts['rail']['integral_guides']=[self.tree]
        self.tree['blocks'][0]['low'][0]+=1
        self.assertTrue(check())

    def test_missing_seat_and_misassociated_tack(self):
        def check():return pop.guide_errors(self.plan,self.parts,self.parts)
        self.parts['tack/A-0']['wire']='harness/B'
        self.assertTrue(check())
        self.parts['tack/A-0']['wire']='harness/A'
        self.tree['wire_seats']=[]
        self.assertTrue(check())

    def test_native_parent_must_have_all_features(self):
        class Parent:pass
        p=Parent()
        native=dict(self.parts,rail=p)
        self.assertTrue(pop.guide_errors(self.plan,self.parts,native))
        p.retention_ribs={'retainer/9':object()}
        self.assertEqual(pop.guide_errors(self.plan,self.parts,native),[])

    def test_guide_is_dimensioned_relative_to_printed_parent(self):
        s=st.cad.primitive([1,1,2],[3,4,5])
        s.update(self.parts['rail'])
        r=next(v for v in ft.features(s)['features'] if v['id']=='retainer/9')
        self.assertEqual(r['xyz_mm'],[0,1,1])
        self.assertEqual(r['size_mm'],[4,4,9])
        self.assertEqual(r['operation'],'union')


    def test_bore_has_centerline_endpoints_and_tangent_in_print_datum(self):
        p=st.cad.primitive([1,2,3],[3,3,3])
        p.update(self.parts['rail'])
        self.tree['bores']=[dict(diameter_mm=2,path=[[[3,2,9],[0,1,0],[3,6,9]]])]
        r=next(v for v in ft.features(p)['features'] if v['id']=='retainer/9.B1.1')
        self.assertEqual(r['xyz_mm'],[2,0,6])
        self.assertEqual(r['end_mm'],[2,4,6])
        self.assertEqual(r['tangent'],[0,1,0])
        self.assertEqual(r['length_mm'],4)
        self.assertEqual(r['diameter_mm'],2)

class IntegratedGuidePopulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=st.design(ROOT)

    def test_erasing_tack_purchase_and_all_candidate_records_still_fails(self):
        d=deepcopy(self.d)
        row=d['inventory'].pop(pop.TACK)
        for key in row['instances']:del d['instances'][key]
        d['routing'].pop('retention')
        for v in d['instances'].values():v.pop('integral_guides',None)
        d['required_native']=list(d['instances'])
        d['required_refs']=list(d['inventory'])
        r=st.runtime_coverage(ROOT,d,d['inventory'],d['instances'])
        self.assertFalse(r['pass'])
        failures=r['functional_errors']
        self.assertTrue(any(v.get('ref')==pop.TACK for v in failures))
        self.assertTrue(any(v.get('error')=='missing_integral_guide'for v in failures))

    def test_all_guide_stock_members_and_features_present(self):
        d=self.d
        self.assertTrue(d['descriptor_coverage']['pass'])
        plan=pop.read(ROOT/pop.GUIDES)
        self.assertIn(pop.GUIDES,d['source_paths'])
        self.assertEqual(pop.guide_errors(plan,d['instances'],d['instances']),[])
        self.assertEqual(sorted(d['inventory'][pop.TACK]['instances']),sorted(pop.tack_row(plan)['instances']))
