"""Bounded native construction controls for prospective PV coupon071.

The absent module is an explicit RED. Ordinary software CI may skip native
behavior only when OCP is absent. PV071_REQUIRE_NATIVE=1 permits no such skip.
No passing software result or in-memory BREP is target-fit qualification.
"""
from fractions import Fraction as F
from io import BytesIO
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "experiments/mechanical_r2_pv_fork_mount_native_071.py"
EPS_MM3 = 1e-6


def closure_payload():
    # This schema permits fixed local source bytes only. The producer and dispatch
    # separately authenticate this manifest and helper bytes before execution.
    return {
        "schema_version": 1,
        "stage_id": "mechanical-pv-fork-mount-071",
        "legacy_producer": {"repository": "https://github.com/pwdel/autonomous-crawler-lab",
                            "commit": "ec3613b07d71b56f0af1f5e352ff44840919b4ca"},
        "legacy_sources": [
            {"path": "experiments/mechanical_r2_cad.py",
             "sha256": "4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d"},
            {"path": "experiments/mechanical_r2_boolean.py",
             "sha256": "ac6921e3e540862207f0e4df64b48b113e4db5aa8a57a12db8807be0fff0e62b"}],
        "runtime": {
            "python": "3.11.15", "system": "Linux", "machine": "x86_64",
            "packages": {"build123d": "0.13.0", "cadquery-ocp-novtk": "8.0.1.1.0",
                         "cadquery-ocp-proxy": "8.0.1.1.0"},
            "lock": {"path": "configs/mechanical-r2/cad-requirements-lock.txt",
                     "sha256": "94ac369b53ce8f61b9443a06126d0c2315431527a06f8b9b3b42ae78051b2e4b"},
            "threads": 1,
            "thread_env": {key: "1" for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                           "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}},
        "native_policy": {"healing": False, "run_parallel": False,
                          "material_threshold_mm3": 1e-6}}


class SubjectCase(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MODULE.is_file(),
                        "071 native construction helper is unimplemented; hosted RED expected")
        spec = importlib.util.spec_from_file_location("pv071_native_contract_subject", MODULE)
        self.subject = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.subject
        spec.loader.exec_module(self.subject)


class SegmentContractTests(SubjectCase):
    def test_segment_preserves_exact_signed_inputs_and_zero_motion(self):
        for delta in ((0, F(-4), F(1)), (0, F(4), F(3)), (0, 0, 0)):
            with self.subTest(delta=delta):
                record = self.subject.segment(F(5, 4), F(3), (F(2), F(4), F(10)), delta)
                self.assertEqual(record, {"radius": F(5, 4), "height": F(3),
                                          "origin": [F(2), F(4), F(10)],
                                          "delta": [F(x) for x in delta]})

    def test_segment_rejects_invalid_or_out_of_domain_motion(self):
        cases = (
            (0, 3, (0, 0, 0), (0, 1, 1)),
            (-1, 3, (0, 0, 0), (0, 1, 1)),
            (1, 0, (0, 0, 0), (0, 1, 1)),
            (1, -3, (0, 0, 0), (0, 1, 1)),
            (float("nan"), 3, (0, 0, 0), (0, 1, 1)),
            (1, float("inf"), (0, 0, 0), (0, 1, 1)),
            (True, 3, (0, 0, 0), (0, 1, 1)),
            (1, 3, (0, float("nan"), 0), (0, 1, 1)),
            (1, 3, (0, 0), (0, 1, 1)),
            (1, 3, (0, 0, 0), (0, 1)),
            (1, 3, (0, 0, 0), (1, 1, 1)),
            (1, 3, (0, 0, 0), (0, 1, 0)),
            (1, 3, (0, 0, 0), (0, 1, -1)),
            (1, 3, (0, 0, 0), (0, float("inf"), 1)),
        )
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.subject.segment(*args)

    def test_known_closure_validates_fixed_sources_without_loading_native(self):
        before = {name for name in sys.modules if name == "OCP" or name.startswith("OCP.")}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "known-closure.json"
            payload = closure_payload()
            path.write_text(json.dumps(payload))
            self.assertEqual(self.subject.validate_closure(path), payload)
        self.assertEqual({name for name in sys.modules if name == "OCP" or name.startswith("OCP.")}, before)

    def test_missing_unknown_and_partial_closure_fail_before_native_loading(self):
        before = {name for name in sys.modules if name == "OCP" or name.startswith("OCP.")}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "bad-closure.json"
            for check in (self.subject.validate_closure, self.subject.load_native):
                with self.assertRaisesRegex(ValueError, "[Cc]losure"):
                    check(path)
            for mutation in ("unknown", "missing", "path", "hash", "runtime", "policy"):
                payload = closure_payload()
                if mutation == "unknown":
                    payload["module_to_import"] = "unreviewed"
                elif mutation == "missing":
                    del payload["legacy_sources"]
                elif mutation == "path":
                    payload["legacy_sources"][0]["path"] = "../../unreviewed.py"
                elif mutation == "hash":
                    payload["legacy_sources"][0]["sha256"] = "0" * 64
                elif mutation == "runtime":
                    payload["runtime"]["threads"] = 2
                else:
                    payload["native_policy"]["healing"] = True
                path.write_text(json.dumps(payload))
                for check in (self.subject.validate_closure, self.subject.load_native):
                    with self.subTest(mutation=mutation, check=check.__name__), self.assertRaisesRegex(ValueError, "[Cc]losure"):
                        check(path)
        self.assertEqual({name for name in sys.modules if name == "OCP" or name.startswith("OCP.")}, before)


class NativeConstructionTests(SubjectCase):
    def setUp(self):
        super().setUp()
        mode = os.environ.get("PV071_REQUIRE_NATIVE", "0")
        self.assertIn(mode, ("0", "1"), "Unknown PV071_REQUIRE_NATIVE mode")
        available = importlib.util.find_spec("OCP") is not None
        if not available:
            if mode == "1":
                self.fail("Required pinned native binding OCP is unavailable; no native skip allowed")
            self.skipTest("Native OCP unavailable in software CI; native qualification unreached")
        closure = os.environ.get("PV071_NATIVE_SOURCE_CLOSURE")
        self.assertTrue(closure, "Native controls require a separately reviewed authenticated source closure")
        self.assertTrue(Path(closure).is_file(), "Native source closure file is missing")
        self.kernel = self.subject.load_native(Path(closure))
        # Independent test observations use pinned bindings only after the helper
        # validates source closure/runtime. No frozen old controller is imported.
        from OCP.BRep import BRep_Tool
        from OCP.BOPAlgo import BOPAlgo_BOP, BOPAlgo_Operation
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.BRepGProp import BRepGProp
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
        from OCP.Bnd import Bnd_Box
        from OCP.GProp import GProp_GProps
        from OCP.TopAbs import TopAbs_IN, TopAbs_ON, TopAbs_OUT
        from OCP.TopoDS import TopoDS, TopoDS_Iterator
        from OCP.collections import List_TopoDS_Shape
        from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
        from build123d.persistence import deserialize_shape, serialize_shape
        self.native = locals()
        self.observer_records = []

    def segment(self, dy=4, dz=3, height=3, z=10, radius=F(5, 4)):
        return self.subject.segment(radius, height, (2, 4, z), (0, dy, dz))

    def walk(self, shape):
        yield shape
        iterator = self.native["TopoDS_Iterator"](shape, True, True)
        while iterator.More():
            yield from self.walk(iterator.Value())
            iterator.Next()

    def state(self, shape):
        self.assertFalse(shape.IsNull(), "Null native result is never zero material")
        raw = self.native["serialize_shape"](shape)
        self.assertIsInstance(raw, bytes)
        self.assertTrue(raw)
        records = []
        for node in self.walk(shape):
            transform = node.Location().Transformation()
            row = {"kind": node.ShapeType().name, "orientation": str(node.Orientation()),
                   "transform": [[transform.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)],
                   "flags": [bool(getattr(node, name)()) for name in
                             ("Free", "Modified", "Checked", "Orientable", "Closed", "Infinite", "Convex")]}
            if node.ShapeType().name in ("TopAbs_VERTEX", "TopAbs_EDGE", "TopAbs_FACE"):
                row["tolerance_mm"] = float(node.TShape().Tolerance()).hex()
            records.append(row)
        return {"raw_sha256": hashlib.sha256(raw).hexdigest(), "raw_bytes": len(raw),
                "occurrences": records}, raw

    def volume(self, shape, positive=False):
        self.assertFalse(shape.IsNull())
        self.assertTrue(self.native["BRepCheck_Analyzer"](shape).IsValid())
        props = self.native["GProp_GProps"]()
        self.native["BRepGProp"].VolumeProperties_s(shape, props)
        volume = float(props.Mass())
        self.assertTrue(math.isfinite(volume))
        self.assertGreaterEqual(volume, 0)
        if positive:
            self.assertGreater(volume, EPS_MM3)
            self.assertEqual(sum(node.ShapeType().name == "TopAbs_SOLID" for node in self.walk(shape)), 1)
        return volume

    def boolean(self, kind, first, second):
        before = [self.state(shape)[0] for shape in (first, second)]
        enum = self.native["BOPAlgo_Operation"]
        choices = {"Common": enum.BOPAlgo_COMMON, "Cut": enum.BOPAlgo_CUT}
        self.assertIn(kind, choices)
        operation = self.native["BOPAlgo_BOP"]()
        args, tools = self.native["List_TopoDS_Shape"](), self.native["List_TopoDS_Shape"]()
        args.Append(first)
        tools.Append(second)
        operation.SetArguments(args)
        operation.SetTools(tools)
        operation.SetOperation(choices[kind])
        operation.SetNonDestructive(True)
        operation.SetRunParallel(False)
        self.assertTrue(operation.NonDestructive())
        self.assertFalse(operation.RunParallel())
        self.assertEqual(operation.Operation(), choices[kind])
        record = {"kind": kind, "algorithm": "BOPAlgo_BOP", "before": before,
                  "diagnostics_available": False}
        self.observer_records.append(record)
        try:
            returned = operation.Perform()
            record["perform_return_is_none"] = returned is None
            # These diagnostics belong to the SAME whole BOP operation, not an
            # input checker, DSFiller, supplied filler or independent precheck.
            errors, warnings = operation.HasErrors(), operation.HasWarnings()
            report = operation.GetReport()
            error_stream, warning_stream = BytesIO(), BytesIO()
            error_dump_return = operation.DumpErrors(error_stream)
            warning_dump_return = operation.DumpWarnings(warning_stream)
            raw_errors, raw_warnings = error_stream.getvalue(), warning_stream.getvalue()
            record.update(has_errors=errors, has_warnings=warnings,
                          report_type=type(report).__module__ + "." + type(report).__name__,
                          raw_errors=raw_errors, raw_warnings=raw_warnings,
                          diagnostics_available=True)
        except Exception as exc:
            record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            raise  # Unavailable diagnostics can never become false flags or zero material.
        # Perform has no IsDone in this pinned hierarchy. Completion is the
        # normal declared return plus its own flags and a checked native result.
        self.assertIsNone(returned)
        self.assertIs(type(errors), bool)
        self.assertIs(type(warnings), bool)
        self.assertIsNotNone(report)
        self.assertEqual(type(report).__name__, "Message_Report")
        self.assertIsNone(error_dump_return)
        self.assertIsNone(warning_dump_return)
        self.assertLessEqual(len(raw_errors), 65536)
        self.assertLessEqual(len(raw_warnings), 65536)
        self.assertFalse(errors)
        self.assertFalse(warnings)
        result = operation.Shape()
        record["result"] = self.state(result)[0]
        self.volume(result)
        after = [self.state(shape)[0] for shape in (first, second)]
        record["after"] = after
        self.assertEqual(after, before)
        return result

    def same_material(self, first, second):
        for a, b in ((first, second), (second, first)):
            self.assertLessEqual(self.volume(self.boolean("Cut", a, b)), EPS_MM3)

    def properties(self, shape):
        props = self.native["GProp_GProps"]()
        self.native["BRepGProp"].VolumeProperties_s(shape, props)
        box = self.native["Bnd_Box"]()
        self.native["BRepBndLib"].AddOptimal_s(shape, box, False, True)
        matrix = props.MatrixOfInertia()
        values = [props.Mass(), *props.CentreOfMass().Coord(),
                  *box.CornerMin().Coord(), *box.CornerMax().Coord(),
                  *(matrix.Value(i, j) for i in (1, 2, 3) for j in (1, 2, 3))]
        self.assertTrue(all(math.isfinite(float(value)) for value in values))
        return values

    def round_trip(self, shape):
        before, raw = self.state(shape)
        restored = self.native["deserialize_shape"](raw)
        self.volume(restored, positive=True)
        after, readback_raw = self.state(restored)
        self.assertEqual([row["kind"] for row in before["occurrences"]],
                         [row["kind"] for row in after["occurrences"]])
        for original, readback in zip(self.properties(shape), self.properties(restored)):
            self.assertLessEqual(abs(original - readback), 1e-6)
        self.same_material(shape, restored)
        self.assertTrue(readback_raw)
        self.assertEqual(self.state(shape)[0], before)
        # Exact raw/readback hashes remain distinct observations. Retention of
        # these bytes in the bounded run artifact is a later execution gate.
        return before, after

    def cylinder(self, spec, at_end=False, height=None):
        radius = float(spec["radius"])
        origin = [float(value) for value in spec["origin"]]
        if at_end:
            origin = [a + float(b) for a, b in zip(origin, spec["delta"])]
        axis = self.native["gp_Ax2"](self.native["gp_Pnt"](*origin), self.native["gp_Dir"](0, 0, 1))
        constructor = self.native["BRepPrimAPI_MakeCylinder"](axis, radius,
                        float(spec["height"] if height is None else height))
        result = constructor.Shape()
        self.assertTrue(constructor.IsDone())
        self.volume(result, positive=True)
        return result

    def point_state(self, shape, point):
        classifier = self.native["BRepClass3d_SolidClassifier"](
            shape, self.native["gp_Pnt"](*(float(value) for value in point)), 0.0)
        return classifier.State()

    def assert_bundle(self, bundle, construction, pieces):
        self.assertEqual(set(bundle), {"shape", "pieces", "construction"})
        self.assertEqual(bundle["construction"], construction)
        self.assertEqual(set(bundle["pieces"]), set(pieces))
        self.volume(bundle["shape"], positive=True)
        for shape in bundle["pieces"].values():
            self.volume(shape, positive=True)

    def test_signed_oblique_sweeps_cover_height_regimes_and_independent_material(self):
        for dy in (-4, 4):
            for dz in (1, 3, 5):
                with self.subTest(dy=dy, dz=dz):
                    spec = self.segment(dy=dy, dz=dz)
                    actual = self.kernel.five_piece(spec)
                    reference = self.kernel.boundary_reference(spec)
                    self.assert_bundle(actual, "five-piece", ("start", "end", "bottom_prism", "top_prism", "rectangle_prism"))
                    self.assert_bundle(reference, "boundary-face", ("start", "top_prism", "curved_prism"))
                    expected = math.pi * 1.25**2 * (3 + dz) + 2 * 1.25 * abs(dy) * 3
                    self.assertLessEqual(abs(self.volume(actual["shape"]) - expected), EPS_MM3)
                    self.assertLessEqual(abs(self.volume(reference["shape"]) - expected), EPS_MM3)
                    self.same_material(actual["shape"], reference["shape"])
                    self.round_trip(actual["shape"])
                    self.round_trip(reference["shape"])

    def test_independent_boundary_parts_have_expected_volume_and_disjoint_interiors(self):
        for dy in (-4, 4):
            with self.subTest(dy=dy):
                spec = self.segment(dy=dy, dz=3)
                reference = self.kernel.boundary_reference(spec)
                self.assert_bundle(reference, "boundary-face", ("start", "top_prism", "curved_prism"))
                pieces = reference["pieces"]
                expected = {"start": math.pi * 1.25**2 * 3,
                            "top_prism": math.pi * 1.25**2 * 3,
                            "curved_prism": 2 * 1.25 * abs(dy) * 3}
                for name, volume in expected.items():
                    self.assertLessEqual(abs(self.volume(pieces[name]) - volume), EPS_MM3)
                names = list(pieces)
                for i, name in enumerate(names):
                    for other in names[i + 1:]:
                        self.assertLessEqual(self.volume(self.boolean("Common", pieces[name], pieces[other])), EPS_MM3)

    def test_rectangle_witness_end_cylinders_and_inclusive_caps_are_real_material(self):
        for dy in (-4, 4):
            with self.subTest(dy=dy):
                spec = self.segment(dy=dy, dz=5)
                actual = self.kernel.five_piece(spec)["shape"]
                start, end = self.cylinder(spec), self.cylinder(spec, at_end=True)
                self.assertLessEqual(self.volume(self.boolean("Cut", start, actual)), EPS_MM3)
                self.assertLessEqual(self.volume(self.boolean("Cut", end, actual)), EPS_MM3)
                # At z14 the allowed fractions are[1/5,4/5]. This point is in
                # their rectangle and outside both endpoint cylinders.
                witness = (F(2), F(4) + F(dy, 2), F(14))
                self.assertEqual(self.point_state(start, witness), self.native["TopAbs_OUT"])
                self.assertEqual(self.point_state(end, witness), self.native["TopAbs_OUT"])
                self.assertEqual(self.point_state(actual, witness), self.native["TopAbs_IN"])
                tangent = (F(13, 4), witness[1], witness[2])
                self.assertEqual(self.point_state(actual, tangent), self.native["TopAbs_ON"])
                outside = (F(7, 2), witness[1], witness[2])
                self.assertEqual(self.point_state(actual, outside), self.native["TopAbs_OUT"])
                for point in ((2, 4, 10), (2, 4 + dy, 18)):
                    self.assertIn(self.point_state(actual, point), (self.native["TopAbs_IN"], self.native["TopAbs_ON"]))

    def test_axial_and_zero_travel_reduce_to_independent_positive_cylinders(self):
        # Qualify the direct observer with positive material before equivalence
        # checks. Two independent2x1x1 boxes overlap by1x1x1: Common and both
        # directed Cuts must each measure1mm3, so a valid-empty shortcut fails.
        boxes = []
        for x in (0, 1):
            constructor = self.native["BRepPrimAPI_MakeBox"](self.native["gp_Pnt"](x, 0, 0), 2, 1, 1)
            box = constructor.Shape()
            self.assertTrue(constructor.IsDone())
            self.assertLessEqual(abs(self.volume(box, positive=True) - 2), EPS_MM3)
            boxes.append(box)
        for kind, first, second in (("Common", boxes[0], boxes[1]),
                                    ("Cut", boxes[0], boxes[1]),
                                    ("Cut", boxes[1], boxes[0])):
            with self.subTest(positive_observer=kind, reversed=first is boxes[1]):
                self.assertLessEqual(abs(self.volume(self.boolean(kind, first, second), positive=True) - 1), EPS_MM3)
        for dz in (0, 5):
            with self.subTest(dz=dz):
                spec = self.segment(dy=0, dz=dz)
                actual = self.kernel.five_piece(spec)
                reference = self.kernel.boundary_reference(spec)
                label = "stationary" if dz == 0 else "axial"
                self.assert_bundle(actual, label, ("source",) if dz == 0 else ("axial",))
                self.assert_bundle(reference, label, ("source",) if dz == 0 else ("axial",))
                known = self.cylinder(spec, height=3 + dz)
                self.same_material(actual["shape"], known)
                self.same_material(reference["shape"], known)
                self.round_trip(actual["shape"])

    def test_driver_fixed_plane_clip_matches_independent_reference_and_end_state(self):
        for height, z, dy, dz in ((6, 244, 3, 2), (3, 247, -3, 3)):
            with self.subTest(height=height, dy=dy, dz=dz):
                spec = self.segment(dy=dy, dz=dz, height=height, z=z, radius=1)
                actual = self.kernel.driver_sweep(spec)
                reference = self.kernel.driver_reference(spec)
                self.assertEqual(set(actual), {"shape", "unclipped", "clip_box", "end_tool", "zero_height_end"})
                self.assertEqual(set(reference), set(actual))
                self.assertEqual(actual["unclipped"]["construction"], "five-piece")
                self.assertEqual(reference["unclipped"]["construction"], "boundary-face")
                self.assert_bundle(actual["unclipped"], "five-piece",
                                   ("start", "end", "bottom_prism", "top_prism", "rectangle_prism"))
                self.assert_bundle(reference["unclipped"], "boundary-face", ("start", "top_prism", "curved_prism"))
                # Independently built generous finite halfspace; only its exact
                # top plane is active. This catches a too-small shared clip box.
                low = self.native["gp_Pnt"](0, min(4, 4 + dy) - 2, z - 1)
                known_box = self.native["BRepPrimAPI_MakeBox"](low, 4, abs(dy) + 4, 251 - z)
                known_box_shape = known_box.Shape()
                self.assertTrue(known_box.IsDone())
                known_clip = self.boolean("Common", reference["unclipped"]["shape"], known_box_shape)
                self.same_material(reference["shape"], known_clip)
                for bundle in (actual, reference):
                    self.volume(bundle["shape"], positive=True)
                    self.volume(bundle["clip_box"], positive=True)
                    # Actual clip-box top vertices, not tolerance-padded AABBs.
                    vertices = [self.native["BRep_Tool"].Pnt_s(self.native["TopoDS"].Vertex_s(node)).Z()
                                for node in self.walk(bundle["clip_box"]) if node.ShapeType().name == "TopAbs_VERTEX"]
                    self.assertTrue(vertices)
                    self.assertEqual(max(vertices), 250)
                    self.assertIn(self.point_state(bundle["shape"], (2, 4 + dy, 250)),
                                  (self.native["TopAbs_IN"], self.native["TopAbs_ON"]))
                    if dz == height:
                        self.assertTrue(bundle["zero_height_end"])
                        self.assertIsNone(bundle["end_tool"])
                    else:
                        self.assertFalse(bundle["zero_height_end"])
                        self.volume(bundle["end_tool"], positive=True)
                        end = self.cylinder(spec, at_end=True, height=height - dz)
                        self.same_material(bundle["end_tool"], end)
                        self.assertLessEqual(self.volume(self.boolean("Cut", end, bundle["shape"])), EPS_MM3)
                    start = self.cylinder(spec)
                    self.assertLessEqual(self.volume(self.boolean("Cut", start, bundle["shape"])), EPS_MM3)
                    # A finite independent box covers the full analytical XY
                    # sweep and z250..251. Common may contain the boundary face,
                    # but must have no positive volume above the fixed plane.
                    low = self.native["gp_Pnt"](0, min(4, 4 + dy) - 2, 250)
                    box = self.native["BRepPrimAPI_MakeBox"](low, 4, abs(dy) + 4, 1)
                    box_shape = box.Shape()
                    self.assertTrue(box.IsDone())
                    self.assertLessEqual(self.volume(self.boolean("Common", bundle["shape"], box_shape)), EPS_MM3)
                self.same_material(actual["shape"], reference["shape"])
                self.round_trip(actual["shape"])
                self.round_trip(reference["shape"])

    def test_driver_rejects_wrong_initial_plane_and_travel_beyond_ending(self):
        for spec in (self.segment(dy=1, dz=1, height=2, z=247),
                     self.segment(dy=1, dz=4, height=3, z=247)):
            for builder in (self.kernel.driver_sweep, self.kernel.driver_reference):
                with self.subTest(spec=spec, builder=builder.__name__), self.assertRaises(ValueError):
                    builder(spec)


if __name__ == "__main__":
    unittest.main()
