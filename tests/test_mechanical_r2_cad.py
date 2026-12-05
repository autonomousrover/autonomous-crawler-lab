"""Synthetic geometry only. Project execution requires a separate frozen run."""
from importlib.util import find_spec
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments import mechanical_r2_cad as cad

NATIVE = find_spec("build123d") is not None
if os.getenv("MECHANICAL_R2_REQUIRE_NATIVE") == "1" and not NATIVE:
    raise RuntimeError("Native suite requires build123d")


class Layout(unittest.TestCase):
    def test_rotated_pad_outside_courtyard_controls_size(self):
        f = cad.footprint('(footprint "fixture" (pad "1" smd rect (at 4 0 90) (size 8 2)) (fp_rect (start -2 -2) (end 2 2) (layer "F.CrtYd")))')
        for a,b in zip(f["bounds"], [-2,-4,5,4]):
            self.assertAlmostEqual(a,b)
        self.assertEqual(f["lands"][0]["number"],"1")

    def test_shelf_grows_and_keeps_each_land_inside(self):
        data = {str(i): [7,4] for i in range(8)}
        (l,w), xy = cad.shelf(data, 24, margin=3, gap=2)
        self.assertEqual(len(xy),8)
        self.assertGreater(w,12)
        for i,(x,y) in xy.items():
            self.assertTrue(3<=x<=l-10 and 3<=y<=w-7)
            for j,(u,v) in xy.items():
                if i!=j:
                    self.assertTrue(abs(u-x)>=9 or abs(v-y)>=6)

    def test_missing_required_station_or_reference_fails(self):
        unit=cad.station("one","fixture")
        cad.add(unit,"R1",[0,0,0],[1,1,1],reference="R1")
        self.assertFalse(cad.coverage({"one":unit},["one","two"],["R1"])["pass"])
        self.assertFalse(cad.coverage({"one":unit},["one"],["R1","R2"])["pass"])
        self.assertTrue(cad.coverage({"one":unit},["one"],["R1"])["pass"])

    def test_battery_tolerance_resizes_pocket(self):
        a=cad.cradle([60,25,10],[0,0,0])
        b=cad.cradle([60,25,10],[4,2,1])
        self.assertEqual(b["instances"]["BT1"]["size"],[64,27,11])
        for i,delta in enumerate([4,2,1]):
            self.assertAlmostEqual(b["pocket_mm"][i]-a["pocket_mm"][i],delta)

    def test_wire_terminations_preserve_both_ends_and_multiplicity(self):
        wires=[dict(segment_id="w1",from_pin="U1.1",to_pin="U2.1",awg="20"),
               dict(segment_id="w2",from_pin="U1.1",to_pin="J2.1",awg="24")]
        ends=cad.terminations(wires,{"U1":"PCB1","U2":"PCB2"})
        self.assertEqual(len(ends["PCB1"]),2)
        self.assertEqual(ends["PCB2"][0]["pin"],"U2.1")


@unittest.skipUnless(NATIVE, "local runtime lacks build123d")
class Native(unittest.TestCase):
    def test_drilled_volume(self):
        shape=cad.native(dict(xyz=[10,20,3],size=[20,10,2],holes=[[5,5,3],[15,5,3]]))
        self.assertTrue(shape.is_valid)
        self.assertAlmostEqual(shape.volume,400-9*math.pi)

    def test_axes_pass_through_board_and_tray(self):
        unit=cad.station("fixture","fixture")
        axes=[[3,3,3],[23,3,3]]
        z=cad.mount(unit,"board",[26,12],axes)
        for x,y,_ in axes:
            probe=cad.native(dict(xyz=[x-1,y-1,-1],size=[2,2,z+4],kind="cylinder"))
            for key in ["board","fixture-tray"]:
                self.assertLess(cad.intersection(probe,cad.native(unit["instances"][key])),1e-7)
        self.assertTrue(cad.inspect(unit)["report"]["local_intersection_pass"])

    def test_region_exempts_only_allowed_overlap(self):
        u=cad.station("fixture","fixture")
        cad.add(u,"a",[0,0,0],[3,3,3])
        cad.add(u,"b",[2,0,0],[2,3,3])
        cad.contact(u,"a","b",[2,0,0],[1,2,3],"fixture")
        report=cad.inspect(u)["report"]
        self.assertAlmostEqual(report["collisions"][0]["outside_mm3"],3)

    def test_battery_travel_detects_obstacle(self):
        u=cad.cradle([60,25,10],[1,1,1])
        self.assertTrue(cad.inspect(u)["report"]["service_pass"])
        cad.add(u,"intruder",[10,10,30],[4,4,4])
        self.assertFalse(cad.inspect(u)["report"]["service_pass"])

    def test_export_and_import(self):
        import build123d as b
        u=cad.station("fixture","fixture")
        cad.add(u,"fixture-part",[0,0,0],[2,3,4],role="printed")
        with TemporaryDirectory() as directory:
            output=Path(directory)/"run"
            cad.export_subassemblies(cad.build_subassemblies({"stations":{"fixture":u}}), output)
            self.assertAlmostEqual(b.import_step(output/"fixture/assembly.step").volume,24)
            self.assertGreater((output/"fixture/fixture-part.stl").stat().st_size,0)

