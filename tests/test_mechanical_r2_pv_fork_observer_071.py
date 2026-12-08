"""Qualification-only observer contract: no C-case or target acceptance.

Missing public APIs fail before any optional native skip. Runtime/source receipts
are supplied by a separately authenticated guarded runner, never fabricated here.
"""
import base64
from copy import deepcopy
from fractions import Fraction
from io import BytesIO
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCOPE_PATH = ROOT / "configs/mechanical-r2/pv071-observer-qualification-scope.json"
NATIVE_PATH = ROOT / "experiments/mechanical_r2_pv_fork_mount_native_071.py"
PURE_PATH = ROOT / "experiments/mechanical_r2_pv_fork_mount_071.py"
CLOSURE_PATH = ROOT / "configs/mechanical-r2/pv071-native-ci-closure.json"
RESERVE, TERMINAL = 131072, 8192


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_source(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ObserverSubject(unittest.TestCase):
    def setUp(self):
        self.assertTrue(NATIVE_PATH.is_file(), "071 native helper source must exist")
        self.subject = load_source(NATIVE_PATH, "pv071_observer_subject")
        self.assertTrue(callable(getattr(self.subject, "load_comparison_observer", None)),
                        "RED: reviewed load_comparison_observer API is absent")
        self.assertTrue(callable(getattr(self.subject, "forecast_observation_storage", None)),
                        "RED: reviewed pure forecast_observation_storage API is absent")
        self.assertTrue(SCOPE_PATH.is_file(), "Committed qualification scope is required")
        self.scope_raw = SCOPE_PATH.read_bytes()
        self.scope = json.loads(self.scope_raw)
        self.scope_sha = sha(self.scope_raw)
        self.assertEqual(self.scope["scope_kind"], "observer-qualification-v1")
        self.assertIs(self.scope["target_case_credit"], False)
        self.assertEqual(self.scope["case_id"], "C03")
        self.assertIsNone(self.scope["case_plan_sha256"])
        self.assertEqual(self.scope["fixture_recipe"]["sha256"], sha(Path(__file__).read_bytes()))
        self.assertEqual(self.scope["fixture_recipe"]["bytes"], Path(__file__).stat().st_size)
        self.pure = load_source(PURE_PATH, "pv071_observer_store_subject")

    def store(self, limits=None):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return self.pure.EvidenceStore(Path(temp.name) / "evidence",
                                       source_sha256=self.pure.BASELINE_SHA256,
                                       attempt_id="observer-qualification", limits=limits)

    def envelope(self, store, roots=()):
        def file_ref(name):
            data = (store.root / name).read_bytes()
            return {"bytes": len(data), "sha256": sha(data)}
        return {"schema_version": 1, "store_audit": store.audit(),
                "index_document": json.loads((store.root / "index.json").read_bytes()),
                "metadata_files": {"index": file_ref("index.json"),
                                   "current": file_ref("current.json"),
                                   "rows_index": file_ref("rows/index.json")
                                   if (store.root / "rows/index.json").exists() else None},
                "scope_sha256": self.scope_sha, "input_root_refs": list(roots)}

    def with_limits(self, envelope, limits):
        """Coherent synthetic pure-forecast input; never an admission receipt."""
        value = deepcopy(envelope)
        old = value["metadata_files"]["index"]["bytes"]
        value["index_document"]["limits"] = dict(limits)
        raw = canonical(value["index_document"])
        value["metadata_files"]["index"] = {"bytes": len(raw), "sha256": sha(raw)}
        delta = len(raw) - old
        for key in ("science_bytes", "physical_bytes"):
            value["store_audit"][key] += delta
        for current, peak in (("science_bytes", "peak_science_bytes"),
                              ("physical_bytes", "peak_physical_bytes")):
            value["store_audit"][peak] = max(value["store_audit"][peak], value["store_audit"][current])
        return value

    def forecast(self, query, envelope, limits):
        return self.subject.forecast_observation_storage(self.scope, query,
                                                         audit=envelope, limits=limits)

    def expected_physical(self, result, envelope):
        n = result["n"]
        m = envelope["metadata_files"]
        i0, j0 = m["index"]["bytes"], m["current"]["bytes"]
        k0 = m["rows_index"]["bytes"] if m["rows_index"] else 0
        self.assertLessEqual(j0, 4096)
        growth = n * 4096 + (10 if result["new_ledger_slots"] else 0)
        return (n * 1925120 + 131072 + (262144 if result["rotation"] else 0) + growth +
                2 * (i0 + n * 65536 + 16384) + 8192 + 2 * (k0 + 4096))


class ObserverPureTests(ObserverSubject):
    def test_invalid_mode_and_control_target_plan_fail_before_native_import(self):
        before = {n for n in __import__("sys").modules if n == "OCP" or n.startswith("OCP.")}
        store = self.store()
        missing_external = store.root / "not-an-authenticated-producer.json"
        common = dict(store=store, observer_scope=SCOPE_PATH, producer_receipt=missing_external)
        with self.assertRaisesRegex(ValueError, "[Mm]ode"):
            self.subject.load_comparison_observer(CLOSURE_PATH, mode="control", **common)
        with self.assertRaisesRegex(ValueError, "[Qq]ualification|[Cc]ase.plan"):
            self.subject.load_comparison_observer(CLOSURE_PATH, mode="qualification", case_plan={}, **common)
        after = {n for n in __import__("sys").modules if n == "OCP" or n.startswith("OCP.")}
        self.assertEqual(before, after)
        self.assertIsNone(store.audit()["current"])

    def test_full_fifteen_blob_packing_is_forecast_for_one_and_three_nodes(self):
        store = self.store()
        root = store.retain_blob("C03", "descriptor", canonical({"pure_forecast_fixture": True,
                                                                   "target_case_credit": False}))
        envelope = self.envelope(store, [root])
        for query, n in (("QSEP", 1), ("QTHREE", 3)):
            with self.subTest(query=query):
                result = self.forecast(query, envelope, store.limits)
                self.assertIs(result["admitted"], True, result)
                self.assertEqual(result["n"], n)
                self.assertEqual(result["terms"]["native_gzip_bytes"], n * 1925120)
                self.assertEqual(result["additional_science_bytes"], self.expected_physical(result, envelope))
                self.assertGreaterEqual(result["additional_case_expanded_bytes"], n * 999424 + n * 4096 + 10 + 65536)
                self.assertEqual(result["new_summary_slots"], 1)
                self.assertEqual(len(result["baseline_token"]), 64)
        self.assertEqual(self.envelope(store, [root]), envelope, "Pure forecast must not write storage")

    def test_complete_forecast_equality_admits_and_one_byte_short_refuses(self):
        store = self.store()
        original = self.envelope(store)
        limits = dict(store.limits)
        for query in ("QSEP", "QTHREE"):
            with self.subTest(query=query):
                # Updating the cap also changes serialized index bytes. Reach a
                # coherent fixed point rather than holding stale metadata sizes.
                for _ in range(8):
                    synthetic = self.with_limits(original, limits)
                    result = self.forecast(query, synthetic, limits)
                    boundary = synthetic["store_audit"]["science_bytes"] + result["additional_science_bytes"] + RESERVE
                    if limits["science_bytes"] == boundary:
                        break
                    limits["science_bytes"] = boundary
                else:
                    self.fail("Source-based pure boundary did not stabilize")
                admitted = self.forecast(query, synthetic, limits)
                self.assertIs(admitted["admitted"], True, admitted)
                short_limits = {**limits, "science_bytes": limits["science_bytes"] - 1}
                short = self.forecast(query, self.with_limits(original, short_limits), short_limits)
                self.assertIs(short["admitted"], False)
                self.assertIn("SCIENCE_HEADROOM", short["reason_codes"])
                self.assertEqual(admitted["additional_science_bytes"], self.expected_physical(admitted, synthetic))
                limits = dict(store.limits)

    def test_nonzero_real_headroom_is_not_the_small_begin_completion_hold(self):
        store = self.store({"science_bytes": RESERVE + 524288})
        envelope = self.envelope(store)
        free = store.limits["science_bytes"] - RESERVE - envelope["store_audit"]["science_bytes"]
        self.assertGreater(free, self.pure.EvidenceStore.RESULT_HOLD)
        result = self.forecast("QSEP", envelope, store.limits)
        self.assertLess(free, result["additional_science_bytes"])
        self.assertIs(result["admitted"], False)
        self.assertIn("SCIENCE_HEADROOM", result["reason_codes"])
        self.assertEqual(self.envelope(store), envelope)

    def test_running_operation_and_missing_source_query_refuse(self):
        store = self.store()
        ref = store.retain_blob("C03", "descriptor", b"pure-before-state")
        store.begin_operation("C03", "QPOS", [ref])
        result = self.forecast("QSEP", self.envelope(store, [ref]), store.limits)
        self.assertIs(result["admitted"], False)
        self.assertIn("RUNNING_OPERATION", result["reason_codes"])
        with self.assertRaisesRegex(ValueError, "[Qq]uery|[Ss]cope"):
            self.forecast("UNKNOWN", self.envelope(store, [ref]), store.limits)
        self.assertEqual(store.audit()["current"]["state"], "RUNNING")

    def test_rotation_expansion_slots_and_component_caps_are_counted(self):
        store = self.store()
        ref = store.retain_blob("C03", "descriptor", b"source-context")
        store.begin_operation("C03", "QPOS", [ref])
        store.commit_operation("QPOS", [ref])
        envelope = self.envelope(store, [ref])
        active = next(s for s in envelope["store_audit"]["shards"] if s["state"] == "ACTIVE")
        limits = {**store.limits, "detail_expanded_bytes": active["bytes"] + 3 * 4096 - 1}
        too_small = self.forecast("QTHREE", self.with_limits(envelope, limits), limits)
        self.assertIs(too_small["admitted"], False, too_small)
        self.assertIn("SUMMARY_TEMPLATE_LIMIT", too_small["reason_codes"])

        # A real default-cap store leaves room for the complete group summary.
        # Fill a genuine ACTIVE ledger; no invented audit counters or observed
        # byte counts are substituted for actual store receipts.
        rotation_store = self.store()
        rotation_refs = [rotation_store.retain_blob(
            "C03", "descriptor", canonical({"pure_rotation_ref": i, "target_case_credit": False}))
            for i in range(16)]
        self.assertEqual(len({ref["expanded_sha256"] for ref in rotation_refs}), 16)
        detail_cap = rotation_store.limits["detail_expanded_bytes"]
        threshold = detail_cap - 3 * 4096
        for i in range(64):
            rotation_store.begin_operation("C03", "FILL" + str(i).zfill(2), rotation_refs)
            rotation_store.commit_operation("FILL" + str(i).zfill(2), rotation_refs)
            actual = rotation_store.audit()
            active_rotation = next(s for s in actual["shards"] if s["state"] == "ACTIVE")
            if active_rotation["bytes"] > threshold:
                break
        else:
            self.fail("64 bounded prior operations did not create the required real rotation baseline")
        self.assertGreater(active_rotation["bytes"], threshold)
        self.assertLessEqual(active_rotation["bytes"], detail_cap)
        rotation_envelope = self.envelope(rotation_store, rotation_refs)
        rotated = self.forecast("QTHREE", rotation_envelope, rotation_store.limits)
        self.assertIs(rotated["admitted"], True, rotated)
        self.assertIs(rotated["rotation"], True)
        self.assertEqual(rotated["new_ledger_slots"], 1)
        self.assertEqual(rotated["terms"]["rotation_bytes"], 262144)
        self.assertEqual(self.envelope(rotation_store, rotation_refs), rotation_envelope)
        for key, value, code in (("case_shards", 1, "CASE_SHARDS"),
                                 ("total_shards", 1, "GLOBAL_SHARDS"),
                                 ("gzip_bytes", 262143, "COMPONENT_GZIP_LIMIT")):
            with self.subTest(limit=key):
                tight = {**store.limits, key: value}
                denied = self.forecast("QTHREE", self.with_limits(envelope, tight), tight)
                self.assertIs(denied["admitted"], False)
                self.assertIn(code, denied["reason_codes"])
        baseline = self.forecast("QTHREE", envelope, store.limits)
        for key, used_key, extra_key, code in (
                ("case_expanded_bytes", "per_case_unique_expanded_bytes", "additional_case_expanded_bytes", "CASE_EXPANSION"),
                ("aggregate_expanded_bytes", "aggregate_unique_expanded_bytes", "additional_aggregate_expanded_bytes", "AGGREGATE_EXPANSION")):
            used = envelope["store_audit"][used_key]
            used = used.get("C03", 0) if isinstance(used, dict) else used
            tight = {**store.limits, key: used + baseline[extra_key] - 1}
            denied = self.forecast("QTHREE", self.with_limits(envelope, tight), tight)
            self.assertIs(denied["admitted"], False)
            self.assertIn(code, denied["reason_codes"])


class ObserverNativeTests(ObserverSubject):
    def setUp(self):
        super().setUp()  # API RED precedes skip; absent implementation cannot hide.
        mode = os.environ.get("PV071_REQUIRE_NATIVE", "0")
        self.assertIn(mode, ("0", "1"))
        if importlib.util.find_spec("OCP") is None:
            if mode == "1":
                self.fail("Required native observer binding is absent; zero skips required")
            self.skipTest("OCP unavailable; observer native qualification remains unexecuted")
        receipt = os.environ.get("PV071_OBSERVER_PRODUCER_RECEIPT")
        self.assertTrue(receipt, "Guarded runner must provide actual authenticated observer producer receipt")
        self.receipt_path = Path(receipt)
        self.assertTrue(self.receipt_path.is_file())
        producer = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(producer["scope_ref"]["sha256"], self.scope_sha)
        self.assertEqual(producer["fixture_recipe_ref"]["sha256"], sha(Path(__file__).read_bytes()))
        self.assertIs(producer["target_case_credit"], False)
        self.store_object = self.store()
        self.observer = self.client(self.store_object)
        # Only after actual factory source/runtime authentication.
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.BRepGProp import BRepGProp
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.GProp import GProp_GProps
        from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
        from build123d.persistence import deserialize_shape
        self.native = locals()
        self.registered, self.observations = {}, {}

    def client(self, store):
        return self.subject.load_comparison_observer(
            CLOSURE_PATH, store=store, mode="qualification", observer_scope=SCOPE_PATH,
            producer_receipt=self.receipt_path, case_plan=None)

    def box(self, operand_id):
        spec = self.scope["operands"][operand_id]
        recipe = self.scope["recipes"][spec["recipe_id"]]
        frame = self.scope["frames"][recipe["frame_id"]]
        low = [Fraction(x) for x in recipe["low_mm"]]
        high = [Fraction(x) for x in recipe["high_mm"]]
        matrix = [[Fraction(x) for x in row] for row in frame["world_transform"]]
        origin = [sum(row[i] * low[i] for i in range(3)) + row[3] for row in matrix]
        axis = self.native["gp_Ax2"](
            self.native["gp_Pnt"](*map(float, origin)),
            self.native["gp_Dir"](*(float(matrix[i][2]) for i in range(3))),
            self.native["gp_Dir"](*(float(matrix[i][0]) for i in range(3))))
        maker = self.native["BRepPrimAPI_MakeBox"](axis, *(float(b - a) for a, b in zip(low, high)))
        shape = maker.Shape()
        self.assertTrue(maker.IsDone())
        self.assertTrue(self.native["BRepCheck_Analyzer"](shape).IsValid())
        return shape

    def register(self, operand_id):
        spec = self.scope["operands"][operand_id]
        if spec["registration"] == "automatic-readback":
            self.register(spec["original_operand_id"])
            return
        if spec["registration"] == "automatic-derived":
            self.assertIn(spec["parent_query_id"], self.observations,
                          "Fixture must explicitly observe its real parent first")
            return
        if operand_id not in self.registered:
            ref = self.observer.register_operand(operand_id, self.box(operand_id))
            self.assert_operand(ref)
            self.registered[operand_id] = ref

    def section(self, ref, store=None):
        store = store or self.store_object
        self.assertEqual(set(ref), {"blob", "section", "section_sha256"})
        raw = store.read_blob(ref["blob"])
        self.assertLessEqual(len(raw), 65536)
        self.assertLessEqual(ref["blob"]["compressed_bytes"], 131072)
        envelope = json.loads(raw)
        self.assertEqual(set(envelope), {"schema_version", "record_kind", "native_state", "boundary_facts",
                                         "box_conformance", "binding", "unavailable_reasons"})
        self.assertEqual(envelope["record_kind"], "pv071-shape-envelope")
        value = envelope[ref["section"]]
        self.assertIsNotNone(value)
        self.assertEqual(sha(canonical(value)), ref["section_sha256"])
        if ref["section"] == "native_state":
            # Independent retained-data decoder, never the production codec.
            self.assertIs(type(value["schema_version"]), int)
            self.assertEqual(value["schema_version"], 2)
            packed = value["occurrences"]
            self.assertIs(type(packed), dict)
            self.assertEqual(set(packed), {"encoding", "count", "rows", "expanded_sha256"})
            self.assertIs(type(packed["encoding"]), str)
            self.assertEqual(packed["encoding"], "pv071-topology-tuples-v1")
            self.assertIs(type(packed["count"]), int)
            self.assertGreaterEqual(packed["count"], 1)
            self.assertLessEqual(packed["count"], 192)
            self.assertIs(type(packed["rows"]), list)
            self.assertEqual(len(packed["rows"]), packed["count"])
            self.assertIs(type(packed["expanded_sha256"]), str)
            allowed_types = {"TopAbs_" + name for name in
                             ("COMPOUND", "COMPSOLID", "SOLID", "SHELL", "FACE", "WIRE", "EDGE", "VERTEX", "SHAPE")}
            allowed_orientations = {"TopAbs_Orientation.TopAbs_" + name for name in
                                    ("FORWARD", "REVERSED", "INTERNAL", "EXTERNAL")}
            full_rows = []
            for items in packed["rows"]:
                self.assertIs(type(items), list)
                self.assertEqual(len(items), 5)
                kind, orientation, placement, flags, tolerance = items
                self.assertIs(type(kind), str)
                self.assertIs(type(orientation), str)
                self.assertIn(kind, allowed_types)
                self.assertIn(orientation, allowed_orientations)
                self.assertIs(type(placement), list)
                self.assertEqual(len(placement), 3)
                for line in placement:
                    self.assertIs(type(line), list)
                    self.assertEqual(len(line), 4)
                    for number in line:
                        self.assertIs(type(number), float, "Native binary64 cannot be coerced from int/bool")
                        self.assertTrue(math.isfinite(number))
                self.assertIs(type(flags), list)
                self.assertEqual(len(flags), 7)
                for flag in flags:
                    self.assertIs(type(flag), bool)
                full = {"type": kind, "orientation": orientation,
                        "placement": [line[:] for line in placement], "flags": flags[:]}
                if kind in ("TopAbs_FACE", "TopAbs_EDGE", "TopAbs_VERTEX"):
                    self.assertIs(type(tolerance), str)
                    try:
                        number = float.fromhex(tolerance)
                    except (ValueError, OverflowError):
                        self.fail("Retained native tolerance must be canonical binary64 hex")
                    self.assertTrue(math.isfinite(number))
                    self.assertGreaterEqual(number, 0)
                    self.assertEqual(number.hex(), tolerance)
                    full["tolerance_mm_hex"] = tolerance
                else:
                    self.assertIsNone(tolerance)
                full_rows.append(full)
            reconstructed = canonical(full_rows)
            self.assertLessEqual(len(reconstructed), 65536)
            self.assertEqual(sha(reconstructed), packed["expanded_sha256"])
        self.assertIs(envelope["binding"]["target_case_credit"], False)
        local = envelope["binding"]["native_state_section"]
        self.assertEqual(local["section_sha256"], sha(canonical(envelope["native_state"])))
        return value

    def assert_operand(self, ref):
        self.assertIs(ref["target_case_credit"], False)
        self.assertEqual(ref["case_id"], "C03")
        key = ref["operand_state_key"]
        state = self.section(key["native_state_ref"])
        binding = self.section(ref["binding_ref"])
        self.assertEqual(binding["registration_id"], key["registration_id"])
        self.assertEqual(state["raw_brep_ref"], key["raw_brep_ref"])
        raw = self.store_object.read_blob(key["raw_brep_ref"])
        self.assertEqual(sha(raw), key["raw_brep_ref"]["expanded_sha256"])
        self.assertIsNotNone(ref["readback_state_key"], "Clean registered/result state requires retained native readback")
        self.assertIsNotNone(ref["readback_binding_ref"])
        if ref["readback_state_key"] is not None:
            readback = ref["readback_state_key"]
            self.assertNotEqual(readback["registration_id"], key["registration_id"])
            self.assertEqual(readback["lineage"]["kind"], "readback")
            self.assertEqual(readback["lineage"]["exact_retained_input_brep_ref"], key["raw_brep_ref"])
            self.section(readback["native_state_ref"])
            readback_binding = self.section(ref["readback_binding_ref"])
            self.assertEqual(readback_binding["registration_id"], readback["registration_id"])

    def assert_diagnostics(self, ref, clean, store=None):
        raw = (store or self.store_object).read_blob(ref)
        self.assertTrue(raw, "Empty streams still require a nonempty diagnostic container")
        container = json.loads(raw)
        self.assertEqual(container["record_kind"], "pv071-boolean-diagnostics")
        for name in ("errors", "warnings"):
            stream = container[name]
            if stream["available"]:
                data = base64.b64decode(stream["raw_base64"], validate=True)
                self.assertLessEqual(len(data), 65536)
                self.assertEqual(stream["raw_bytes"], len(data))
                self.assertEqual(stream["raw_sha256"], sha(data))
                if clean:
                    self.assertEqual(data, b"")
            else:
                self.assertIsNone(stream["raw_base64"])
                self.assertIsNone(stream["raw_bytes"])
                self.assertIsNone(stream["raw_sha256"])
                self.assertIsNotNone(stream["exception"])

    def observe(self, query):
        for operand_id in self.scope["queries"][query]["ordered_operand_ids"]:
            self.register(operand_id)
        before = json.loads((self.store_object.root / "index.json").read_bytes())
        result = self.observer.observe_boolean(query)
        self.observations[query] = result
        self.assertEqual(result["status"], "recorded-clean")
        self.assertIs(result["storage_committed"], True)
        self.assertIs(result["target_case_credit"], False)
        receipt = self.store_object.require_committed(query)
        self.assertEqual({k: val for k, val in result["operation_receipt_ref"].items() if k != "attempt_id"}, receipt)
        boolean = json.loads(self.store_object.read_blob(result["boolean_state_ref"]))
        self.assertEqual(boolean["algorithm"], "BOPAlgo_BOP")
        self.assertEqual(boolean["selected_operation"], self.scope["queries"][query]["operation"])
        self.assertIs(boolean["non_destructive"], True)
        self.assertIs(boolean["run_parallel"], False)
        self.assertEqual(boolean["perform_return"], "normal-none")
        self.assertIs(boolean["has_errors"], False)
        self.assertIs(boolean["has_warnings"], False)
        self.assertEqual(boolean["report_type"], "OCP.OCP.Message.Message_Report")
        self.assert_diagnostics(result["diagnostics_ref"], clean=True)
        self.assert_operand(result["result_ref"])
        after = json.loads((self.store_object.root / "index.json").read_bytes())
        added = [v["ref"] for k, v in after["blobs"].items() if k not in before["blobs"]]
        self.assertLessEqual(len(added), 15, "No extra binding/conformance/observation/proof blobs")
        self.assertLessEqual(sum(ref["expanded_bytes"] for ref in added), 999424)
        self.assertLessEqual(sum(ref["compressed_bytes"] for ref in added), 1925120)
        return result

    def qualify(self, observation, proofs=None, expected=None):
        result = self.observer.qualify_volume(observation, observation["proof_refs"] if proofs is None else proofs)
        self.assertIs(result["target_case_credit"], False)
        self.assertEqual(result["status"], "eligible", result)
        self.assertTrue(math.isfinite(result["signed_volume_mm3"]))
        if expected is not None:
            self.assertLessEqual(abs(result["signed_volume_mm3"] - expected), 1e-12)
        summary = json.loads(self.store_object.read_blob(result["summary_ref"]))
        self.assertIs(summary["target_case_credit"], False)
        self.assertIs(summary["native_case_completion"], False)
        self.assertLessEqual(len(canonical(summary)), 65536)
        return result

    def actual_volume(self, observation):
        ref = observation["result_ref"]["operand_state_key"]["raw_brep_ref"]
        shape = self.native["deserialize_shape"](self.store_object.read_blob(ref))
        self.assertFalse(shape.IsNull())
        self.assertTrue(self.native["BRepCheck_Analyzer"](shape).IsValid())
        props = self.native["GProp_GProps"]()
        self.native["BRepGProp"].VolumeProperties_s(shape, props)
        value = float(props.Mass())
        self.assertTrue(math.isfinite(value))
        return value

    def test_real_positive_common_both_cuts_and_fuse_defeat_empty_observer(self):
        for query, expected in (("QPOS", 1), ("QCUTF", 1), ("QCUTR", 1), ("QFUSE", 3)):
            with self.subTest(query=query):
                observed = self.observe(query)
                self.assertLessEqual(abs(self.actual_volume(observed) - expected), 1e-12)
                self.qualify(observed, expected=expected)

    def test_genuine_empty_seeds_and_real_empty_input_warning_guard(self):
        for query in ("QSEP", "QCONTAIN", "QSELF"):
            with self.subTest(query=query):
                observed = self.observe(query)
                self.assertTrue(observed["proof_refs"], "Genuine typed native fact seed is required")
                state = self.section(observed["result_ref"]["operand_state_key"]["native_state_ref"])
                self.assertEqual(state["classification"], "valid-empty-material")
                self.assertEqual(state["shape_type"], "TopAbs_COMPOUND")
                self.assertIsNone(state["bounds_mm"])
                self.assertIsNone(state["com_mm"])
                self.assertIsNone(state["central_inertia"])
                self.assertEqual(self.actual_volume(observed), 0)
                self.qualify(observed, expected=0)
        # Genuine qualified empty must reach the actual owning FUSE. The OCCT
        # reference predicts EmptyShape warning; this is a strict failure guard,
        # never an algebra shortcut, warning waiver or target negative-control pass.
        query = self.scope["queries"]["QEMPTY"]
        for operand in query["ordered_operand_ids"]:
            self.register(operand)
        real_perform = self.observer._perform_once
        captured = []
        def perform(operation):
            captured.append(operation)
            return real_perform(operation)
        failure, unexpected, returned = None, None, None
        with patch.object(type(self.observer), "_perform_once", side_effect=perform):
            try:
                returned = self.observer.observe_boolean("QEMPTY")
            except self.subject.NativeFailure as exc:
                failure = exc
            except Exception as exc:
                unexpected = exc
        self.assertEqual(len(captured), 1, "Qualified empty must reach one genuine owning Perform")
        owner = captured[0]
        owned_errors, owned_warnings = owner.HasErrors(), owner.HasWarnings()
        error_stream, warning_stream = BytesIO(), BytesIO()
        error_return = owner.DumpErrors(error_stream)
        warning_return = owner.DumpWarnings(warning_stream)
        errors, warnings = error_stream.getvalue(), warning_stream.getvalue()
        context = canonical({"actual_has_errors": owned_errors, "actual_has_warnings": owned_warnings,
                             "actual_errors_b64": base64.b64encode(errors).decode("ascii"),
                             "actual_warnings_b64": base64.b64encode(warnings).decode("ascii"),
                             "unexpected_exception": None if unexpected is None else
                             {"type": type(unexpected).__name__, "message": str(unexpected)},
                             "returned_status": None if returned is None else returned["status"]}).decode()
        self.assertIsNone(error_return, context)
        self.assertIsNone(warning_return, context)
        self.assertIsNone(unexpected, context)
        self.assertIsNotNone(failure, "Unexpected clean empty-input outcome; actual evidence: " + context)
        self.assertIs(type(failure), self.subject.NativeFailure, context)
        self.assertEqual(failure.stage, "native", context)
        self.assertIs(owned_errors, False, context)
        self.assertIs(owned_warnings, True, context)
        self.assertIn(b"BOPAlgo_AlertEmptyShape", warnings, context)
        observed = failure.observation_ref
        self.assertEqual(observed["query_id"], "QEMPTY")
        self.assertIn(observed["status"], ("recorded-failed", "partial"), context)
        self.assertIs(observed["storage_committed"], True)
        empty_state = self.section(observed["argument_ref"]["operand_state_key"]["native_state_ref"])
        self.assertEqual(empty_state["classification"], "valid-empty-material")
        boolean = json.loads(self.store_object.read_blob(observed["boolean_state_ref"]))
        self.assertIs(boolean["has_errors"], owned_errors)
        self.assertIs(boolean["has_warnings"], owned_warnings)
        self.assertEqual(boolean["perform_return"], "normal-none")
        report = owner.GetReport()
        self.assertEqual(boolean["report_type"], type(report).__module__ + "." + type(report).__name__)
        self.assert_diagnostics(observed["diagnostics_ref"], clean=False)
        diagnostics = json.loads(self.store_object.read_blob(observed["diagnostics_ref"]))
        for name, actual in (("errors", errors), ("warnings", warnings)):
            self.assertIs(diagnostics[name]["available"], True)
            self.assertEqual(base64.b64decode(diagnostics[name]["raw_base64"], validate=True), actual)
        # TreatEmptyShape may provide a real result despite the warning. Preserve
        # whatever the same native owner can actually return; never invent zero.
        actual_shape, shape_reason = None, None
        try:
            actual_shape = owner.Shape()
            if actual_shape.IsNull():
                shape_reason = "native Shape returned null"
        except Exception as exc:
            shape_reason = type(exc).__name__ + ": " + str(exc)
        if shape_reason is None:
            self.assertEqual(observed["status"], "recorded-failed", context)
            self.assertIsNotNone(observed["result_ref"], "Accessible actual Shape must be retained")
            self.assertIs(boolean["result_available"], True)
            if self.native["BRepCheck_Analyzer"](actual_shape).IsValid():
                props = self.native["GProp_GProps"]()
                self.native["BRepGProp"].VolumeProperties_s(actual_shape, props)
                self.assertLessEqual(abs(self.actual_volume(observed) - float(props.Mass())), 1e-12)
        else:
            self.assertIsNone(observed["result_ref"], shape_reason)
            self.assertIs(boolean["result_available"], False)
            self.assertTrue(boolean["partial_failures"], "Unavailable native result needs an explicit reason")
        self.store_object.require_committed("QEMPTY")  # Storage completion is not geometric credit.
        measurement = self.observer.qualify_volume(observed, [])
        self.assertEqual(measurement["status"], "failed")
        self.assertIsNone(measurement["signed_volume_mm3"])
        self.assertIs(measurement["target_case_credit"], False)

    def test_genuine_other_registration_and_placed_rotated_frame_proofs_cannot_transfer(self):
        original = self.observe("QSEP")
        self.qualify(original, expected=0)
        for query in ("QSEP2", "QROT"):
            with self.subTest(query=query):
                other = self.observe(query)
                self.qualify(other, expected=0)  # Otherwise-valid destination, not a broken fixture.
                with self.assertRaisesRegex(ValueError, "^Proof binding mismatch"):
                    self.observer.qualify_volume(other, original["proof_refs"])
                wrong = deepcopy(original["proof_refs"][0])
                wrong["binding"]["query_id"] = query
                wrong["proof_ref_sha256"] = sha(canonical({k: val for k, val in wrong.items() if k != "proof_ref_sha256"}))
                with self.assertRaisesRegex(ValueError, "^Proof binding mismatch"):
                    self.observer.qualify_volume(other, [wrong])

    def test_direction_and_automatic_readback_lineage_bind_real_proofs(self):
        forward = self.observe("QCONTAIN")
        self.qualify(forward, expected=0)
        reverse = self.observe("QREVERSE")
        self.qualify(reverse, expected=26)
        with self.assertRaisesRegex(ValueError, "^Proof binding mismatch"):
            self.observer.qualify_volume(reverse, forward["proof_refs"])
        identity = self.observe("QSELF")
        self.qualify(identity, expected=0)
        readback = self.observe("QREADBACK")
        self.qualify(readback, expected=0)
        a = readback["argument_ref"]["operand_state_key"]
        b = readback["tool_ref"]["operand_state_key"]
        self.assertNotEqual(a["registration_id"], b["registration_id"])
        self.assertEqual(b["lineage"]["kind"], "readback")
        with self.assertRaisesRegex(ValueError, "^Proof binding mismatch"):
            self.observer.qualify_volume(readback, identity["proof_refs"])

    def test_three_real_operations_commit_before_readback_children_and_one_summary(self):
        group = self.scope["groups"][self.scope["queries"]["QTHREE"]["group_id"]]
        self.assertEqual(group["readback_policy"], "qualification-directed-comparisons")
        self.assertIs(self.scope["target_case_credit"], False)
        from OCP.BOPAlgo import BOPAlgo_Operation
        real_perform, owners = self.observer._perform_once, []
        def perform(operation):
            owners.append(operation)
            return real_perform(operation)  # Observation-only spy: no native injection.
        with patch.object(type(self.observer), "_perform_once", side_effect=perform):
            main = self.observe("QTHREE")
            self.assertEqual(set(main["required_query_ids"]), {"QTHREEF", "QTHREER"})
            self.store_object.require_committed("QTHREE")
            forward = self.observe("QTHREEF")
            reverse = self.observe("QTHREER")
        self.assertEqual(len(owners), 3, "Qualification control requires all three real operations")
        for owner, kind in zip(owners, ("COMMON", "CUT", "CUT")):
            self.assertEqual(owner.Operation(), getattr(BOPAlgo_Operation, "BOPAlgo_" + kind))
            self.assertIs(owner.HasErrors(), False)
            self.assertIs(owner.HasWarnings(), False)
        all_proofs = main["proof_refs"] + forward["proof_refs"] + reverse["proof_refs"]
        self.qualify(main, proofs=all_proofs, expected=1)
        audit = self.store_object.audit()
        summaries = [s for s in audit["shards"] if s["kind"] == "summary"]
        self.assertEqual(len(summaries), 1)
        self.assertLessEqual(audit["per_case_shards"]["C03"], 2)
        self.assertIs(audit["native_qualified"], False)
        self.assertIs(audit["whole_vehicle_qualified"], False)
        for query in ("QTHREE", "QTHREEF", "QTHREER"):
            self.assertEqual(self.store_object.require_committed(query)["state"], "COMMITTED")

    def test_boundary_and_tiny_positive_and_disjoint_fragment_material_stay_distinct(self):
        touching = self.observe("QTOUCH")
        state = self.section(touching["result_ref"]["operand_state_key"]["native_state_ref"])
        self.assertIn(state["classification"], ("boundary-only", "valid-empty-material"))
        self.assertEqual(self.actual_volume(touching), 0)
        measurement = self.observer.qualify_volume(touching, touching["proof_refs"])
        self.assertEqual(measurement["status"], "incomplete")
        self.assertIsNone(measurement["signed_volume_mm3"])
        self.assertIn("UNSUPPORTED_CONTACT_PROOF", measurement["reason_codes"])
        for query, expected in (("QLOW", 0.5e-6), ("QHIGH", 1.5e-6), ("QFRAGMENT", 2)):
            with self.subTest(query=query):
                observed = self.observe(query)
                state = self.section(observed["result_ref"]["operand_state_key"]["native_state_ref"])
                self.assertEqual(state["classification"], "positive-3D")
                self.assertGreater(state["signed_volume_mm3"], 0, "No EPS clamping")
                if query == "QFRAGMENT":
                    self.assertEqual(len(state["solid_components"]), 2)
                self.assertLessEqual(abs(self.actual_volume(observed) - expected), 1e-12)
                self.qualify(observed, expected=expected)

    def test_real_nonzero_insufficient_storage_starts_no_perform_or_begin(self):
        store = self.store({"science_bytes": RESERVE + 524288})
        observer = self.client(store)
        for operand in ("A", "BSEP"):
            observer.register_operand(operand, self.box(operand))
        before = {str(p.relative_to(store.root)): p.read_bytes() for p in store.root.rglob("*") if p.is_file()}
        self.assertGreater(store.limits["science_bytes"] - RESERVE - store.audit()["science_bytes"], 0)
        with patch.object(type(observer), "_perform_once", side_effect=AssertionError("Perform forbidden on refusal")) as perform:
            with self.assertRaises(self.subject.NativeFailure) as caught:
                observer.observe_boolean("QSEP")
            self.assertIs(type(caught.exception), self.subject.NativeFailure)
            self.assertEqual(caught.exception.stage, "preflight")
            self.assertIsNone(caught.exception.observation_ref)
            self.assertIs(caught.exception.forecast["admitted"], False)
            self.assertIn("SCIENCE_HEADROOM", caught.exception.forecast["reason_codes"])
            perform.assert_not_called()
        self.assertIsNone(store.audit()["current"])
        after = {str(p.relative_to(store.root)): p.read_bytes() for p in store.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_perform_exception_keeps_actual_partial_diagnostics_and_denies_dependent(self):
        for operand in ("A", "BSEP", "A2", "BSEP2"):
            self.register(operand)
        with patch.object(type(self.observer), "_perform_once",
                          side_effect=RuntimeError("qualification injected Perform failure")) as perform:
            with self.assertRaises(self.subject.NativeFailure) as caught:
                self.observer.observe_boolean("QSEP")
            self.assertIs(type(caught.exception), self.subject.NativeFailure)
            self.assertEqual(caught.exception.stage, "native")
            observed = caught.exception.observation_ref
            self.assertIn(observed["status"], ("recorded-failed", "partial"))
            self.assertIsNotNone(observed["failure_ref"])
            self.assert_diagnostics(observed["diagnostics_ref"], clean=False)
            perform.assert_called_once()
        if observed["storage_committed"]:
            self.store_object.require_committed("QSEP")
        else:
            self.assertEqual(self.store_object.audit()["current"]["state"], "RUNNING")
        with patch.object(type(self.observer), "_perform_once", side_effect=AssertionError("Dependent forbidden")) as perform:
            with self.assertRaises(self.subject.NativeFailure):
                self.observer.observe_boolean("QSEP2")
            perform.assert_not_called()
        measurement = self.observer.qualify_volume(observed, [])
        self.assertEqual(measurement["status"], "failed")
        self.assertIsNone(measurement["signed_volume_mm3"])

    def test_actual_source_geometry_and_mutated_section_refs_are_rejected(self):
        store = self.store()
        observer = self.client(store)
        wrong_native = self.box("BOVER")  # Real valid box, wrong source placement for A.
        with patch.object(type(observer), "_perform_once", side_effect=AssertionError("No Boolean for wrong source")) as perform:
            with self.assertRaises(self.subject.NativeFailure) as caught:
                observer.register_operand("A", wrong_native)
            self.assertIs(type(caught.exception), self.subject.NativeFailure)
            self.assertEqual(caught.exception.stage, "validation")
            perform.assert_not_called()
        observed = self.observe("QPOS")
        self.qualify(observed, expected=1)
        wrong = deepcopy(observed)
        wrong["argument_ref"]["operand_state_key"]["native_state_ref"]["section_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "[Ss]ection|[Ss]tate|[Bb]inding|[Rr]eference"):
            self.observer.qualify_volume(wrong, wrong["proof_refs"])

    def test_owning_native_warning_and_error_keep_accessible_results_and_full_streams(self):
        # Source-inspected exact binding: AlertWithShape constructor and owning
        # BOPAlgo_Options.AddWarning/AddError. This is a declared failure harness,
        # never a passing native/control result or waiver of the historical alert.
        from OCP.BOPAlgo import BOPAlgo_AlertFaceBuilderUnusedEdges
        for method, flag, stream_name in (("AddWarning", "has_warnings", "warnings"),
                                          ("AddError", "has_errors", "errors")):
            with self.subTest(injected_owning_status=method):
                store = self.store()
                observer = self.client(store)
                for operand in ("A", "BSEP"):
                    observer.register_operand(operand, self.box(operand))
                real_perform = observer._perform_once
                def perform(operation):
                    value = real_perform(operation)
                    getattr(operation, method)(BOPAlgo_AlertFaceBuilderUnusedEdges(operation.Shape()))
                    return value
                with patch.object(type(observer), "_perform_once", side_effect=perform):
                    with self.assertRaises(self.subject.NativeFailure) as caught:
                        observer.observe_boolean("QSEP")
                self.assertIs(type(caught.exception), self.subject.NativeFailure)
                self.assertEqual(caught.exception.stage, "native")
                observed = caught.exception.observation_ref
                self.assertEqual(observed["status"], "recorded-failed")
                self.assertIs(observed["storage_committed"], True)
                state = json.loads(store.read_blob(observed["boolean_state_ref"]))
                self.assertEqual(state["perform_return"], "normal-none")
                self.assertIs(state[flag], True)
                self.assertIsNotNone(observed["result_ref"], "Accessible warning-bearing result is failure evidence")
                self.assertTrue(all(ref is not None for ref in observed["after_state_refs"]))
                self.assert_diagnostics(observed["diagnostics_ref"], clean=False, store=store)
                streams = json.loads(store.read_blob(observed["diagnostics_ref"]))
                raw = base64.b64decode(streams[stream_name]["raw_base64"], validate=True)
                self.assertIn(b"BOPAlgo_AlertFaceBuilderUnusedEdges", raw)
                self.assertEqual(store.require_committed("QSEP")["state"], "COMMITTED")
                measure = observer.qualify_volume(observed, [])
                self.assertEqual(measure["status"], "failed")
                self.assertIsNone(measure["signed_volume_mm3"])

    def test_postperform_retention_failure_preserves_begin_and_no_eligible_result(self):
        for operand in ("A", "BSEP"):
            self.register(operand)
        real_perform = self.observer._perform_once
        real_retain = self.store_object.retain_blob
        ran = []
        def perform(operation):
            result = real_perform(operation)
            ran.append(True)
            return result
        def fail_after_perform(*args, **kwargs):
            if ran:
                raise OSError("qualification persistent retention failure")
            return real_retain(*args, **kwargs)
        with patch.object(type(self.observer), "_perform_once", side_effect=perform), \
                patch.object(self.store_object, "retain_blob", side_effect=fail_after_perform):
            with self.assertRaises(self.subject.NativeFailure) as caught:
                self.observer.observe_boolean("QSEP")
        self.assertEqual(len(ran), 1, "Failure must be after the genuine native operation")
        self.assertIs(type(caught.exception), self.subject.NativeFailure)
        self.assertEqual(caught.exception.stage, "retention")
        audit = self.store_object.audit()
        self.assertEqual(audit["current"]["state"], "RUNNING")
        self.assertTrue(audit["committed_prefix_valid"])
        with self.assertRaisesRegex(ValueError, "committed|[Uu]nresolved"):
            self.store_object.require_committed("QSEP")


if __name__ == "__main__":
    unittest.main()
