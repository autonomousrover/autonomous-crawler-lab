"""Material selection and machining checks use dimensions only."""
from pathlib import Path
import importlib.util
import json
import unittest
from copy import deepcopy
from experiments import mechanical_r2_study as st, mechanical_r2_material_plan as mp
from experiments import mechanical_r2_features as features
ROOT=Path(__file__).resolve().parents[1]
GNSS = "wing/GNSS-socket-strip"
FINISHED_GNSS_MM = [29, 7.75, 1.6]
GNSS_BLANK_MM = [29, 9, 1.6]

class Stock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=st.design(ROOT)
        cls.plan=mp.finished_plan(cls.d['materials'])
        cls.sizes={k:[y-x for x,y in zip(*st.cad.bounds(r))]for k,r in cls.d['instances'].items()}

        # Descriptor bounds include the base and unions. They do not subtract edge reliefs.
        cls.sizes[GNSS] = FINISHED_GNSS_MM.copy()

    def test_gnss_finish_and_purchased_blank_have_independent_dimensions(self):
        path = ROOT / "research/sources/mechanical-r2-materials-2026-12-05/materials.json"
        source = json.loads(path.read_bytes())
        original = deepcopy(source)
        plan = mp.finished_plan(source)
        self.assertEqual(source, original)
        self.assertEqual(source["parts"][GNSS]["cut_mm"], GNSS_BLANK_MM)
        row = plan["parts"][GNSS]
        self.assertEqual(row["cut_mm"], FINISHED_GNSS_MM)
        self.assertEqual(row["sheet_cut_mm"], GNSS_BLANK_MM)
        self.assertEqual(row["blank_xy_mm"], [43, 45.8])
        self.assertEqual(row["stock"], "bare-fr4")
        stock = plan["stocks"][row["stock"]]
        self.assertEqual(stock, source["stocks"]["bare-fr4"])
        self.assertEqual(stock["mpn"], "1.6FR4-1218NA")
        self.assertEqual(stock["blank_mm"], [305, 457, 1.6])
        self.assertFalse(stock["physical_qualification"])

    def test_gnss_descriptor_keeps_trim_and_bore_geometry(self):
        part = self.d["instances"][GNSS]
        schedule = features.features(part)
        self.assertEqual(schedule["base"]["size_mm"], GNSS_BLANK_MM)
        edge, = [row for row in schedule["features"]
                 if row["operation"] == "subtract" and row["kind"] == "box"]
        self.assertLessEqual(edge["xyz_mm"][0], 0)
        self.assertGreaterEqual(edge["xyz_mm"][0] + edge["size_mm"][0], 29)
        self.assertLessEqual(edge["xyz_mm"][2], 0)
        self.assertGreaterEqual(edge["xyz_mm"][2] + edge["size_mm"][2], 1.6)
        trim = edge["xyz_mm"][1] + edge["size_mm"][1]
        self.assertLessEqual(edge["xyz_mm"][1], 0)
        self.assertAlmostEqual(trim, 1.25)
        bores = [row for row in schedule["features"]
                 if row["operation"] == "subtract" and row["kind"] == "cylinder"]
        socket_axes = [row["axis_mm"] for row in bores if row["diameter_mm"] == 1.549]
        self.assertEqual(len(socket_axes), 6)
        self.assertAlmostEqual(min(y for _, y in socket_axes) - trim - 1.549/2, 1.4755)
        x0, y0, _ = schedule["datum_xyz_mm"]
        mounts = [(round(x0 + x, 6), round(y0 + y, 6)) for row in bores
                  if row["diameter_mm"] == 3.5 for x, y in [row["axis_mm"]]]
        self.assertCountEqual(mounts, [(239, 174), (259, 174)])

    def test_gnss_audit_rejects_wrong_finished_width_even_with_correct_blank(self):
        for width in (9, 7.5):
            with self.subTest(width=width):
                sizes = {**self.sizes, GNSS: [29, width, 1.6]}
                failures = mp.audit(self.plan, sizes)["failures"]
                self.assertTrue(any(row.get("part") == GNSS
                                    and "installed envelope differs" in row["errors"]
                                    for row in failures))

    def test_gnss_audit_keeps_full_stock_reservation_after_trim(self):
        for width in (8, 10):
            with self.subTest(reserved_width=width):
                plan = deepcopy(self.plan)
                plan["parts"][GNSS]["sheet_cut_mm"][1] = width
                self.assertFalse(mp.audit(plan, self.sizes)["pass"])
        plan = deepcopy(self.plan)
        plan["parts"][GNSS]["blank_xy_mm"][1] = 457 - 3 - 8
        self.assertTrue(any(row.get("part") == GNSS and "blank edge" in row["errors"]
                            for row in mp.audit(plan, self.sizes)["failures"]))
        plan = deepcopy(self.plan)
        neighbor = next(row for key, row in plan["parts"].items()
                        if key != GNSS and row["stock"] == "bare-fr4")
        plan["parts"][GNSS]["blank_xy_mm"] = neighbor["blank_xy_mm"].copy()
        self.assertFalse(mp.audit(plan, self.sizes)["pass"])

    def test_all_materials_fit_blanks_and_nominal_parts(self):
        report=mp.audit(self.plan,self.sizes)
        self.assertTrue(report['pass'],report['failures'][:3])
        self.assertEqual(report['cut_count'],211)
        self.assertEqual(report['blank_count'],7)
        self.assertEqual(report['quantity_check'],211)
        self.assertFalse(report['fabrication_ready'])

    def test_three_small_inserts_use_oversized_workholding_coupons(self):
        items=[q for q in self.plan['parts'].values() if q['role']=='board' and q['cut_mm'][1]==2.9]
        self.assertEqual(len(items),3)
        for q in items:
            self.assertGreaterEqual(q['workpiece_mm'][1],8)
            self.assertGreaterEqual(q['workpiece_mm'][0],12)
            self.assertFalse(q['vendor_finished_cut'])
            self.assertIn('fixture',self.plan['processes'][q['process']])

    def test_overlapping_or_missized_stock_fails(self):
        p=deepcopy(self.plan)
        first,second=[k for k,r in p['parts'].items()if r['stock']=='bare-fr4'][:2]
        p['parts'][second]['blank_xy_mm']=p['parts'][first]['blank_xy_mm']
        self.assertFalse(mp.audit(p,self.sizes)['pass'])
        p=deepcopy(self.plan)
        p['parts'][second]['cut_mm']=[1,2,3]
        self.assertFalse(mp.audit(p,self.sizes)['pass'])
        p=deepcopy(self.plan)
        p['stocks']['epoxy-832b']['kit_volume_ml']=.1
        self.assertFalse(mp.audit(p,self.sizes)['pass'])

    @unittest.skipUnless(importlib.util.find_spec('build123d'),'Hosted source-derived splice fixture')
    def test_lap_tin_envelope_has_continuity_and_resin_cover(self):
        for sign in (1,-1):
            # Source-derived 0.5 square stem and 2×7×2 resin fixture at artificial origin.
            box=st.cad.primitive
            joint=box([0,0,0],[2,7,2])
            tail=box([.62,7 if sign==1 else -3,.62],[.76,3,.76])
            stem=box([.75,-4.5 if sign==1 else 2.5,.75],[.5,9,.5])
            mp.thermistor_lap(joint,tail,stem)
            a,b,c=map(st.cad.native,[joint,tail,stem])
            self.assertAlmostEqual(a.volume,21)
            self.assertAlmostEqual(st.cad.intersection(a,b),0)
            self.assertAlmostEqual(st.cad.intersection(b,c),0)
            self.assertAlmostEqual(b.distance_to(c),0)
            self.assertGreater(st.cad.intersection(b,c.translate((.01,0,0))),0)
            self.assertEqual(joint['splice']['overlap_mm'],4.5)
            self.assertEqual(joint['splice']['side_cover_mm'],.5)


    def test_sensor_joint_stops_on_the_removable_cap(self):
        for station,ref in [('battery','TH101'),('battery','TH201'),('PCB8','TH301')]:
            for i in (0,1):
                p=next(v for v in self.d['local']['stations'][station]['bearings'] if v['name']==ref+'-joint'+str(i)+' throat')
                self.assertEqual(p['anchor'],ref+'-cap')

    @unittest.skipUnless(importlib.util.find_spec('build123d'),'Hosted source-derived fixture')
    def test_sensor_cap_nested_in_socket_recess_without_overlap(self):
        # Isolated representative cap and mating pod on a fixture datum.
        rec=self.d['instances']
        origin=rec['PCB8/TH301-cap']['xyz']
        def native(name):
            r=st.moved(rec['PCB8/TH301-'+name],[-x for x in origin])
            return st.cad.native(r)
        cap=native('cap')
        pod=native('pod')
        self.assertAlmostEqual(st.cad.intersection(pod,cap),0)
        for name in ('joint0','joint1'):
            s=native(name)
            self.assertAlmostEqual(st.cad.intersection(s,cap),0)
            self.assertGreater(st.cad.intersection(s.translate((0,-.02,0)),cap),.015)

