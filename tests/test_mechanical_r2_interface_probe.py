import gzip
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_interface_probe as probe


def properties(x, bounds=0, volume=1, valid=True):
    return dict(com_mm=[x, 0, 0], bounds_mm=[[bounds, 0, 0], [1, 1, 1]],
                volume_mm3=volume, valid=valid)


def mock_native_identity(first, second):
    return dict(is_equal=first is second, is_same=first is second, is_partner=first is second)


class ProbeTests(unittest.TestCase):
    def test_shape_inspection_uses_ocp8_face_and_edge_downcasts(self):
        face_kind, edge_kind, vertex_kind = object(), object(), object()
        face = SimpleNamespace(ShapeType=lambda: face_kind,
                               TShape=lambda: SimpleNamespace(Tolerance=lambda: 1e-7))
        edge = SimpleNamespace(ShapeType=lambda: edge_kind)
        typed_face, typed_edge = object(), object()
        downcast_face = Mock(return_value=typed_face)
        downcast_edge = Mock(return_value=typed_edge)
        is_closed = Mock(return_value=True)
        adaptor = Mock(return_value=SimpleNamespace(GetType=lambda: "GeomAbs_Cylinder"))
        checker = SimpleNamespace(Result=lambda _: SimpleNamespace(Status=lambda: ["NoError"]),
                                  IsValid=lambda: True)
        modules = {
            "OCP.BRep": SimpleNamespace(BRep_Tool=SimpleNamespace(IsClosed_s=is_closed)),
            "OCP.BRepAdaptor": SimpleNamespace(BRepAdaptor_Surface=adaptor),
            "OCP.BRepCheck": SimpleNamespace(BRepCheck_Analyzer=lambda _: checker),
            "OCP.TopAbs": SimpleNamespace(
                TopAbs_FACE=face_kind, TopAbs_EDGE=edge_kind, TopAbs_VERTEX=vertex_kind),
            "OCP.TopoDS": SimpleNamespace(
                TopoDS=SimpleNamespace(Face=downcast_face, Edge=downcast_edge)),
        }
        with (patch.dict(sys.modules, modules),
              patch.object(probe, "native_occurrences", side_effect=[[((), face)], [((0,), edge)]]),
              patch.object(probe, "occurrence_state", return_value={"shape_type": "TopAbs_FACE"}),
              patch("experiments.mechanical_r2_system_cad.properties", return_value=properties(0)),
              patch("experiments.mechanical_r2_routing_support.state", return_value=("stable",))):
            result = probe.inspect_shape(SimpleNamespace(wrapped=face))

        downcast_face.assert_called_once_with(face)
        downcast_edge.assert_called_once_with(edge)
        adaptor.assert_called_once_with(typed_face)
        is_closed.assert_called_once_with(typed_edge, typed_face)
        self.assertEqual(result["subshapes"][0]["surface"], "GeomAbs_Cylinder")
        self.assertEqual(result["subshapes"][0]["seam_occurrences"], [(0,)])

    def test_exact_matching_recovers_greedy_ambiguity(self):
        left = [properties(0), properties(0.00015)]
        right = [properties(0.000075), properties(0)]
        result = probe.correspondence(left, right)
        self.assertEqual(result["edges"], [[0, 1], [0]])
        self.assertEqual(result["assignment"], [1, 0])
        self.assertTrue(result["perfect"])

    def test_distinct_identical_occurrences_preserve_multiplicity(self):
        first = properties(0)
        second = properties(0)
        self.assertTrue(probe.correspondence([first, second], [first, second])["perfect"])
        self.assertFalse(probe.correspondence([first, second], [first])["perfect"])

    def test_shared_reference_still_has_two_occurrences(self):
        one = properties(0)
        self.assertTrue(probe.correspondence([one, one], [one, one])["perfect"])
        self.assertFalse(probe.correspondence([one], [one, one])["perfect"])
        self.assertFalse(probe.correspondence([], [])["perfect"])

    def test_edges_obey_each_gate_and_validity(self):
        first = properties(0)
        for other in [properties(0.0001), properties(0, bounds=0.002),
                      properties(0, volume=1.000003), properties(0, valid=False),
                      properties(float("nan")), None]:
            with self.subTest(other=other):
                self.assertEqual(probe.correspondence([first], [other])["edges"], [[]])
        self.assertTrue(probe.correspondence([first], [properties(0, volume=1.000001)])["perfect"])

    def test_copy_needs_geometry_and_independent_native_identity(self):
        original = properties(0)
        self.assertFalse(probe.copy_verified(original, original, True))
        self.assertFalse(probe.copy_verified(original, properties(0.00001), False))
        self.assertTrue(probe.copy_verified(original, properties(0), False))

    def test_invalid_unknown_unbounded_or_mutated_common_has_no_measurement(self):
        self.assertIsNone(probe.common_volume(False, 3e-9, 1, True, False))
        self.assertIsNone(probe.common_volume(True, 0, 1, True, False))
        self.assertIsNone(probe.common_volume(True, float("nan"), 1, True, False))
        self.assertIsNone(probe.common_volume(True, 2, 1, True, False))
        self.assertIsNone(probe.common_volume(True, 1e-7, 1, False, False))
        self.assertEqual(probe.common_volume(True, 0, 1, True, True), 0)
        self.assertEqual(probe.common_volume(True, 1e-7, 1, True, False), 1e-7)

    def test_step_artifact_keeps_original_gzip_and_cleans_owned_scratch(self):
        raw = b"#12 = PRODUCT('exterior/panel'); MANIFOLD_SOLID_BREP("
        compressed = gzip.compress(raw, mtime=7)
        inputs = probe.Inputs("unused")
        with TemporaryDirectory() as directory, patch.object(inputs, "packet", return_value=compressed):
            out = Path(directory) / "payload"
            out.mkdir()
            owned = Path(directory) / "owned-scratch"
            owned.mkdir()
            with (patch.dict(os.environ, {"TMPDIR": str(owned)}),
                  self.assertRaisesRegex(RuntimeError, "import failed")):
                with inputs.step("units/roof.step.gz", out) as (scratch, evidence):
                    self.assertEqual(scratch.parent.parent, owned)
                    self.assertEqual(scratch.read_bytes(), raw)
                    self.assertEqual(evidence["sha256"], probe.digest(raw))
                    self.assertEqual(evidence["uncompressed_size_bytes"], len(raw))
                    self.assertEqual(evidence["compressed_sha256"], probe.digest(compressed))
                    raise RuntimeError("import failed")
            self.assertFalse(scratch.exists())
            retained = out / "units-roof.step.gz"
            self.assertEqual(list(out.iterdir()), [retained])
            self.assertEqual(retained.read_bytes(), compressed)
            with self.assertRaises(FileExistsError):
                with inputs.step("units/roof.step.gz", out):
                    self.fail("Replay overwrote the artifact")

    def test_coupon_puts_uncompressed_exchange_in_owned_scratch_even_on_import_failure(self):
        child = SimpleNamespace(wrapped=object())
        solids = [child] * 34
        retained = [*range(26), 32, 33]
        built = {"retained_indices": retained, "shape": child, "solids": solids}
        trace = dict(source=child, solids=solids, oriented=solids, moved=solids, offset=0)
        design = {"exterior": {"panel_spec": {"junction_index": 32, "rotation_deg": 0},
                               "panel_front_z_mm": 0, "panel_center_xy_mm": [0, 0]}}
        report = {"reimport": {"missing": [["exterior/panel", 26]]}}
        paths = []

        def export(_shape, path):
            paths.append(path)
            path.write_bytes(b"synthetic STEP")
            return True

        def fail_import(_path):
            raise ValueError("synthetic import failure")

        fake = SimpleNamespace(export_step=export, import_step=fail_import)
        with TemporaryDirectory() as directory:
            owned = Path(directory) / "owned-scratch"
            out = Path(directory) / "payload"
            owned.mkdir()
            out.mkdir()
            with (patch.dict(os.environ, {"TMPDIR": str(owned)}),
                  patch.dict(sys.modules, {"build123d": fake}),
                  patch.object(probe, "capture_panel_pose", return_value=(built, trace)),
                  patch.object(probe, "solid_occurrences", return_value=[((0,), child)]),
                  patch.object(probe, "occurrence_names", return_value=[]),
                  patch.object(probe, "occurrence_state", return_value={}),
                  patch.object(probe, "identity", side_effect=mock_native_identity),
                  patch.object(probe, "panel_matcher_trace", return_value={"exact_producer_occurrence": True}),
                  patch("experiments.mechanical_r2_system_cad.flatten", return_value=[]),
                  patch("experiments.mechanical_r2_system_cad.properties", return_value=properties(0))):
                probe.panel_source(design, out, report, properties(0))
            self.assertEqual([path.name for path in paths], ["posed-panel.step", "posed-junction.step"])
            self.assertTrue(all(path.parent.parent == owned for path in paths))
            self.assertEqual(list(owned.iterdir()), [])
            self.assertEqual(gzip.decompress((out / "posed-panel.step.gz").read_bytes()), b"synthetic STEP")
            self.assertEqual(gzip.decompress((out / "posed-junction.step.gz").read_bytes()), b"synthetic STEP")
            result = json.loads((out / "panel-coupons.json").read_text())
            self.assertIn("synthetic import failure", result["full_panel"]["error"])
            self.assertIn("synthetic import failure", result["junction_only"]["error"])

    def test_exchange_without_source_preserves_indexed_inventory_and_resolves_singleton(self):
        first, second = ("harness", 3), ("tack", 0)
        harness, tack = object(), object()
        h1, h2, t1 = object(), object(), object()
        props = {h1: properties(3), h2: properties(4), t1: properties(10)}
        with patch.object(probe, "label_tree", return_value=[(("harness",), harness),
                                                            (("tack",), tack)]), \
             patch.object(probe, "solid_occurrences", side_effect=lambda shape: (
                 [((7,), h1), ((3,), h2)] if shape is harness else [((2,), t1)])), \
             patch("experiments.mechanical_r2_system_cad.properties", side_effect=props.__getitem__), \
             patch.object(probe, "variants") as variants:
            result = probe.replay_pair(object(), None, first, second,
                                       {"harness": properties(3.5, volume=2), "tack": props[t1]},
                                       [0, 1], False)
        unresolved, resolved = result["operand_basis"]
        self.assertEqual(unresolved["recorded"], first)
        self.assertEqual([row["occurrence"] for row in unresolved["named_occurrences"]],
                         [(7,), (3,)])
        self.assertIsNone(unresolved["selected_occurrence"])
        self.assertEqual(resolved["selected_occurrence"], (2,))
        self.assertIsNone(result["variants"])
        variants.assert_not_called()

    def test_exchange_without_source_queries_two_verified_singletons(self):
        first, second = ("parent", 0), ("tack", 0)
        parent, tack = object(), object()
        props = {parent: properties(3), tack: properties(4)}
        with patch.object(probe, "label_tree", return_value=[(("parent",), parent),
                                                            (("tack",), tack)]), \
             patch.object(probe, "solid_occurrences", side_effect=lambda shape: [((4,), shape)]), \
             patch("experiments.mechanical_r2_system_cad.properties", side_effect=props.__getitem__), \
             patch.object(probe, "variants", return_value={"observed": True}) as variants:
            result = probe.replay_pair(object(), None, first, second, {"parent": props[parent], "tack": props[tack]},
                                       [1, 0], True)
        self.assertEqual(result["variants"], {"observed": True})
        self.assertIsNone(result["source_first_only_in_exchange"])
        variants.assert_called_once_with([parent, tack], [1, 0], True)

    def test_source_property_error_retains_failure_and_replays_verified_singleton(self):
        source_parent, source_tack, parent, tack = [object() for _ in range(4)]
        parent_props, tack_props = properties(3), properties(4)

        def measure(shape):
            if shape is source_parent:
                raise ValueError("source property failure")
            return {parent: parent_props, tack: tack_props, source_tack: tack_props}[shape]

        with patch.object(probe, "label_tree", return_value=[(("parent",), parent), (("tack",), tack)]), \
             patch.object(probe, "solid_occurrences", side_effect=lambda shape: [((4,), shape)]), \
             patch("experiments.mechanical_r2_system_cad.properties", side_effect=measure), \
             patch.object(probe, "variants", return_value={"observed": True}), \
             patch.object(probe, "observe_common", return_value={"gross_mm3": None}) as observe:
            result = probe.replay_pair(object(), (source_parent, source_tack), ("parent", 0), ("tack", 0),
                                       {"parent": parent_props}, [0, 1], True)
        basis = result["operand_basis"][0]
        self.assertEqual(basis["reconstructed_child_properties"], {"error": "ValueError: source property failure"})
        self.assertEqual(basis["selected_occurrence"], (4,))
        self.assertEqual(result["variants"], {"observed": True})
        self.assertIsNone(result["source_first_only_in_exchange"])
        observe.assert_called_once_with(parent, source_tack)

    def test_panel_inventory_property_failure_retains_siblings_and_unmatched_occurrence(self):
        from types import SimpleNamespace

        first, broken, last = [
            SimpleNamespace(wrapped=SimpleNamespace(), label=label) for label in ("first", "bad", "last")]
        solids = [first, broken, last]
        panel = SimpleNamespace(solids=lambda: solids, label="", children=[])

        def measure(shape):
            if shape is broken:
                raise ValueError("panel property failure")
            return properties(0 if shape is first else 1)

        for solid in solids:
            solid.wrapped.IsPartner = lambda other, solid=solid: solid.wrapped is other
        with patch.object(probe, "solid_occurrences", return_value=list(enumerate(solids))), \
             patch.object(probe, "occurrence_state", return_value={}), \
             patch.object(probe, "identity", side_effect=mock_native_identity), \
             patch("experiments.mechanical_r2_system_cad.properties", side_effect=measure):
            rows = probe.table(panel)["occurrences"]
        self.assertEqual([row["path"] for row in rows], [0, 1, 2])
        self.assertEqual(rows[1]["properties"], {"error": "ValueError: panel property failure"})
        graph = probe.with_residuals([properties(0), properties(2), properties(1)],
                                     [row["properties"] for row in rows])
        self.assertEqual(graph["edges"], [[0], [], [2]])
        self.assertEqual(graph["unmatched_right"], [1])
        self.assertIsNone(graph["residuals"][0][1])

    def test_candidate_property_error_preserves_other_evidence_without_selecting(self):
        owner, broken, same, tack = [object() for _ in range(4)]

        def measure(shape):
            if shape is broken:
                raise ValueError("imported candidate property failure")
            return {same: properties(3), tack: properties(4)}[shape]

        with patch.object(probe, "label_tree", return_value=[(("parent",), owner), (("tack",), tack)]), \
             patch.object(probe, "solid_occurrences", side_effect=lambda shape: (
                 [((7,), broken), ((2,), same)] if shape is owner else [((4,), tack)])), \
             patch("experiments.mechanical_r2_system_cad.properties", side_effect=measure), \
             patch.object(probe, "variants") as variants:
            result = probe.replay_pair(object(), (same, tack), ("parent", 0), ("tack", 0), {}, [0, 1], True)
        parent, tack = result["operand_basis"]
        self.assertEqual(parent["named_occurrences"][0]["properties"],
                         {"error": "ValueError: imported candidate property failure"})
        self.assertFalse(parent["named_occurrences"][0]["strict_counterpart"])
        self.assertTrue(parent["named_occurrences"][1]["strict_counterpart"])
        self.assertIsNone(parent["selected_occurrence"])
        self.assertEqual(tack["selected_occurrence"], (4,))
        self.assertIsNone(result["variants"])
        variants.assert_not_called()

    def test_capture_tracks_actual_producer_local_objects_and_restores_profile(self):
        import sys

        supplier = object()
        source_child, transformed = object(), object()

        def producer():
            source = supplier
            solids = [source_child]
            oriented = [transformed]
            moved = [transformed]
            offset = [1, 2, 3]
            return {"solids": {0: moved[0]}}

        previous = sys.getprofile()
        built, trace = probe.capture_panel_pose(producer)
        self.assertIs(sys.getprofile(), previous)
        self.assertIs(trace["source"], supplier)
        self.assertIs(trace["solids"][0], source_child)
        self.assertIs(trace["moved"][0], built["solids"][0])

        def broken():
            raise RuntimeError("supplier failed")

        with self.assertRaisesRegex(RuntimeError, "supplier failed"):
            probe.capture_panel_pose(broken)
        self.assertIs(sys.getprofile(), previous)

    def test_panel_occurrence_trace_rejects_cross_import_and_duplicate(self):
        supplier, foreign, moved, another = object(), object(), object(), object()
        with patch.object(probe, "identity", side_effect=mock_native_identity):
            self.assertIsNone(probe.unique_occurrence(
                supplier, [((32,), foreign)])["resolved_path"])
            self.assertIsNone(probe.unique_occurrence(
                moved, [((5,), moved), ((26,), moved)])["resolved_path"])
            self.assertEqual(probe.unique_occurrence(
                moved, [((26,), another), ((5,), moved)])["resolved_path"], (5,))

    def test_panel_matcher_row_requires_exact_unambiguous_identity_under_permutation(self):
        key, other_key = ("exterior/panel", 26), ("exterior/panel", 8)
        junction, duplicate_geometry = object(), object()
        link = dict(source={"resolved_path": (32,)}, posed={"resolved_path": (5,)},
                    producer_return_identity={"is_equal": True})
        with patch.object(probe, "identity", side_effect=mock_native_identity):
            matched = probe.panel_matcher_trace(junction, {other_key: duplicate_geometry, key: junction},
                                                key, link)
            self.assertEqual(matched["verified_reconstructed_row"], key)
            permuted = probe.panel_matcher_trace(junction, {other_key: junction, key: duplicate_geometry},
                                                 key, link)
            self.assertEqual(permuted["junction"]["resolved_path"], other_key)
            self.assertIsNone(permuted["verified_reconstructed_row"])
            ambiguous = probe.panel_matcher_trace(junction, {other_key: junction, key: junction}, key, link)
            self.assertIsNone(ambiguous["verified_reconstructed_row"])

    def test_exchange_rejects_duplicates_despite_a_strict_property_edge(self):
        first, second = ("parent", 0), ("tack", 0)
        owner, child, duplicate, tack = object(), object(), object(), object()
        props = {child: properties(0), duplicate: properties(0), tack: properties(5)}
        with patch.object(probe, "label_tree", return_value=[(("parent",), owner), (("tack",), tack)]), \
             patch.object(probe, "solid_occurrences", side_effect=lambda shape: (
                 [((0,), child), ((1,), duplicate)] if shape is owner else [((0,), tack)])), \
             patch("experiments.mechanical_r2_system_cad.properties", side_effect=props.__getitem__), \
             patch.object(probe, "variants") as variants:
            result = probe.replay_pair(object(), (child, tack), first, second, {}, [0, 1], True)
        parent = result["operand_basis"][0]
        self.assertTrue(all(row["strict_counterpart"] for row in parent["named_occurrences"]))
        self.assertIsNone(parent["selected_occurrence"])
        variants.assert_not_called()

    def test_blob_identity(self):
        probe.require_digest(b"", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "test")
        with self.assertRaisesRegex(ValueError, "test"):
            probe.require_digest(b"changed", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "test")

    def test_printed_parent_rejects_unrecorded_solid_index(self):
        seat = {"bond": "tack", "wire": "wire", "at": 1}
        guide = {"id": "guide", "wire_seats": [seat]}
        design = {"instances": {
            "parent": {"id": "parent", "integral_guides": [guide]},
            "tack": {"kind": "tack", "retainer": "guide", "wire": "wire"},
            "wire": {"id": "wire", "path": [None]}},
            "routing": {"retention": {"trees": {"guide": {"anchor": "parent"}}}}}
        self.assertEqual(probe.seat_for(design, ("parent", 0), ("tack", 0))[2], seat)
        with self.assertRaises(ValueError):
            probe.seat_for(design, ("parent", 1), ("tack", 0))

    def test_recorded_pair_retains_argument_order_and_rejects_ambiguity(self):
        first, second = ("a", 2), ("b", 0)
        row = {"pair": [list(second), list(first)], "gross_mm3": 0}
        report = {"errors": [], "native_pairs": [row]}
        self.assertIs(probe.recorded_pair(report, first, second), row)
        with self.assertRaises(ValueError):
            probe.recorded_pair(report, ("a", 1), second)
        report["errors"] = [row]
        with self.assertRaises(ValueError):
            probe.recorded_pair(report, first, second)


def run_native_regressions():
    """Run only by explicit request with the admitted, exact CAD toolchain."""
    from importlib.metadata import version
    import platform

    class NativeProbeTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            if platform.python_version() != "3.11.15":
                raise RuntimeError("The native probe regression requires Python 3.11.15")
            lock = probe.ROOT / "configs/mechanical-r2/cad-requirements-lock.txt"
            for pin in lock.read_text().splitlines():
                name, expected = pin.split("==")
                actual = version(name)
                if actual != expected:
                    raise RuntimeError(f"{name} requires {expected}, observed {actual}")

        def test_box_surfaces_and_periodic_cylinder_seam(self):
            import build123d as b

            box = probe.inspect_shape(b.Box(1, 1, 1))
            faces = [row for row in box["subshapes"] if row["shape_type"] == "TopAbs_FACE"]
            self.assertTrue(box["valid"])
            self.assertEqual(len(faces), 6)
            for face in faces:
                self.assertIn(face["surface"], ("GeomAbs_Plane", "GeomAbs_SurfaceType.GeomAbs_Plane"))
                self.assertEqual(face["seam_occurrences"], [])

            cylinder = probe.inspect_shape(b.Cylinder(1, 1))
            faces = [row for row in cylinder["subshapes"] if row["shape_type"] == "TopAbs_FACE"]
            self.assertTrue(cylinder["valid"])
            periodic = [row for row in faces if row["surface"] in ("GeomAbs_Cylinder", "GeomAbs_SurfaceType.GeomAbs_Cylinder")]
            self.assertEqual(len(periodic), 1)
            self.assertIsInstance(periodic[0]["seam_occurrences"], list)
            self.assertTrue(periodic[0]["seam_occurrences"])

        def test_analytic_common_controls(self):
            controls = probe.controls()
            expected = {"disjoint": 0, "touching": 0,
                        "positive_below_pair_gate": 5e-7, "positive_above_pair_gate": 2e-6}
            self.assertEqual(controls.keys(), expected.keys())
            for name, expected_mm3 in expected.items():
                with self.subTest(control=name):
                    control = controls[name]
                    self.assertNotIn("error", control)
                    self.assertTrue(control["agrees"], control)
                    observed = control["observed"]
                    self.assertEqual(observed["errors"], [])
                    self.assertAlmostEqual(observed["gross_mm3"], expected_mm3, delta=1e-9)
                    self.assertEqual(observed["exceeds_pair_threshold"], expected_mm3 > 1e-6)
                    self.assertTrue(all(observed["operands_unchanged"]))

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(NativeProbeTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        sys.exit(0 if run_native_regressions() else 1)
    unittest.main()
