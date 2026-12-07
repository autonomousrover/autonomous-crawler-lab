"""Pure, unapplied contract fixtures for the PCB8 relief successor."""
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from experiments import mechanical_r2_pcb8_relief_probe as subject
from experiments import mechanical_r2_pcb8_relief_material as material_subject


REAL_CAPTURE_STATE = subject.capture_state
REAL_VERIFY_INPUTS = subject.verify_inputs


SOLID = "TopAbs_SOLID"
UNCERTIFIED = "Unbounded volume or empty result without certified separation/contact"
COMMON_BYTES = b"synthetic raw Common receipt"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fresh_pair(name):
    owners = tuple(object() for _ in range(2))
    operands = tuple(SimpleNamespace(wrapped=object(), key=f"{name}-{i}") for i in range(2))
    return owners, operands


def states(operands):
    return tuple(dict(root_type=SOLID, closed=True, valid=True, solid_count=1,
                      owner_is_same=True, flags=[False, True], transform=[0, 0, 0],
                      sha256=digest(x.key.encode())) for x in operands)


def common_sample(arm):
    nominal = arm == "nominal"
    return dict(completed=True, raw_dimension=-1 if nominal else 3,
                raw_result_type="TopAbs_ShapeEnum.TopAbs_COMPOUND",
                raw=dict(valid=True, fingerprint=digest(COMMON_BYTES), shape_counts=(
                    {"TopAbs_COMPOUND": 1} if nominal else {"TopAbs_COMPOUND": 1, "TopAbs_SOLID": 1})),
                gross_mm3=None if nominal else .012,
                exceeds_pair_threshold=None if nominal else True,
                operands_unchanged=[True, True], errors=[UNCERTIFIED] if nominal else [])


class DistanceAdapterTests(unittest.TestCase):
    def setUp(self):
        self.owners, self.operands = fresh_pair("distance")
        self.native = Mock()
        self.native.Perform.return_value = True
        self.native.IsDone.return_value = True
        self.native.NbSolution.return_value = 1
        self.native.InnerSolution.return_value = False
        self.native.Value.return_value = .125
        self.native.PointOnShape1.return_value = SimpleNamespace(X=lambda: 0, Y=lambda: 0, Z=lambda: 0)
        self.native.PointOnShape2.return_value = SimpleNamespace(X=lambda: .125, Y=lambda: 0, Z=lambda: 0)
        self.snapshot = Mock(side_effect=lambda owners, pair: states(pair))
        self.factory = Mock(return_value=self.native)
        self.calls = Mock()
        self.calls.attach_mock(self.snapshot, "snapshot")
        self.calls.attach_mock(self.factory, "construct")
        self.calls.attach_mock(self.native, "native")
        self.enterContext(patch.object(subject, "capture_state", self.snapshot))
        self.enterContext(patch.object(subject, "new_extrema", self.factory))

    def test_calls_actual_adapter_in_order_on_exact_roots(self):
        result = subject.observe_distance(self.owners, self.operands)
        a, b = (operand.wrapped for operand in self.operands)
        self.assertEqual(self.calls.mock_calls, [
            call.snapshot(self.owners, self.operands), call.construct(),
            call.native.SetMultiThread(False), call.native.SetDeflection(1e-7),
            call.native.LoadS1(a), call.native.LoadS2(b), call.native.Perform(),
            call.native.IsDone(), call.native.NbSolution(), call.native.InnerSolution(),
            call.native.Value(), call.native.PointOnShape1(1), call.native.PointOnShape2(1),
            call.snapshot(self.owners, self.operands),
        ])
        self.assertIs(result["inner_solution"], False)
        self.assertEqual(result["distance_mm"], .125)

    def test_bad_root_closedness_or_owner_stops_before_loading(self):
        baseline = states(self.operands)
        for defect in ({"root_type": "TopAbs_COMPOUND"}, {"closed": False},
                       {"valid": False}, {"solid_count": 2}, {"owner_is_same": False}):
            with self.subTest(defect=defect):
                self.snapshot.side_effect = None
                self.snapshot.return_value = ({**baseline[0], **defect}, baseline[1])
                with self.assertRaises(ValueError):
                    subject.observe_distance(self.owners, self.operands)
                self.factory.assert_not_called()

    def test_completion_failure_skips_all_distance_getters(self):
        for method in ("Perform", "IsDone"):
            with self.subTest(method=method):
                self.native.reset_mock()
                self.native.Perform.return_value = method != "Perform"
                self.native.IsDone.return_value = method != "IsDone"
                with self.assertRaises(ValueError):
                    subject.observe_distance(self.owners, self.operands)
                self.native.InnerSolution.assert_not_called()
                self.native.Value.assert_not_called()

    def test_missing_containment_status_and_solution_inconsistency_fail(self):
        self.native.InnerSolution.side_effect = AttributeError("binding unavailable")
        with self.assertRaises((AttributeError, ValueError)):
            subject.observe_distance(self.owners, self.operands)
        self.native.InnerSolution.side_effect = None
        self.native.Value.return_value = .5
        with self.assertRaises(ValueError):
            subject.observe_distance(self.owners, self.operands)
        self.native.NbSolution.return_value = 65
        self.native.PointOnShape1.reset_mock()
        with self.assertRaises(ValueError):
            subject.observe_distance(self.owners, self.operands)
        self.native.PointOnShape1.assert_not_called()

    def test_state_or_brep_change_after_distance_denies(self):
        before = states(self.operands)
        for change in ({"flags": [True, True]}, {"sha256": "0" * 64}):
            with self.subTest(change=change):
                self.snapshot.side_effect = [before, ({**before[0], **change}, before[1])]
                with self.assertRaises(ValueError):
                    subject.observe_distance(self.owners, self.operands)


    def test_bridge_retains_complete_rejected_native_state_records(self):
        operands = tuple(SimpleNamespace(wrapped=Mock()) for _ in range(2))
        owners = tuple(SimpleNamespace(wrapped=object(), solids=lambda x=x: [x],
                                       label=f"synthetic-owner-{i}") for i, x in enumerate(operands))
        for operand in operands:
            operand.wrapped.IsSame.side_effect = lambda other, w=operand.wrapped: other is w
        incomplete = dict(root_type=SOLID, valid=True, closed=True, solid_count=1,
                          observation_stable=False, flags=[False, ["changed-during-read"]],
                          properties=None, placement={"synthetic": True}, sha256="a" * 64)
        captured = [dict(incomplete) for _ in range(4)]
        context = SimpleNamespace(retain_brep=Mock(), retain_report=Mock())
        token = subject.ACTIVE.set(context)
        try:
            with patch.object(subject, "material_module", return_value=material_subject), \
                 patch.object(material_subject, "_state", side_effect=captured), \
                 patch.object(subject.historical, "native_occurrences", side_effect=(
                     [((), operands[0].wrapped)], [((), operands[1].wrapped)])):
                with self.assertRaises(ValueError):
                    REAL_CAPTURE_STATE(owners, operands)
        finally:
            subject.ACTIVE.reset(token)
        self.assertEqual(context.retain_report.call_count, 2)
        for recorded in context.retain_report.call_args_list:
            name, state = recorded.args
            self.assertTrue(name.startswith("state-") and name.endswith(".json.gz"))
            self.assertIs(state["observation_stable"], False)
            self.assertEqual(state["flags"], incomplete["flags"])
            self.assertIs(state["owner_state"]["observation_stable"], False)
            self.assertEqual(state["placement"], incomplete["placement"])


class VerifiedContextAssemblyTests(unittest.TestCase):
    def test_verified_real_scope_translates_screw_membership_for_both_arms(self):
        # Isolate verified-context assembly; archive, transport and namespace proofs
        # are separate gates. Real frozen scope bytes keep this field mapping honest.
        root = Path(subject.__file__).resolve().parents[1]
        pins067 = json.loads((root / "configs/dispatch/native-gnss067-attempt01-inputs.json").read_bytes())
        frozen = pins067["frozen_hashes"]
        scope = json.loads((root / subject.SCOPE).read_bytes())
        pins = {"frozen_hashes": frozen,
                "supplemental_current": {name: digest((root / name).read_bytes())
                                         for name in subject.SUPPLEMENTS}}
        geometry = set(subject.gnss.REPLACEMENTS)
        native_inputs = SimpleNamespace(env={}, hashes=dict(frozen),
            packet=lambda name: json.dumps({"instances": {}} if name == "native-properties.json"
                                            else {"pairs": []}).encode())
        recorded = {"pair": scope["operand_order"], "gross_mm3": .011918107087989722}
        with patch.object(subject.historical, "Inputs", return_value=native_inputs), \
             patch.object(subject, "read_pins", return_value=pins), \
             patch.object(subject.gnss, "archive", return_value=({}, {}, geometry)), \
             patch.object(subject.gnss, "check_imports"), \
             patch.object(subject.historical, "recorded_pair", return_value=recorded):
            context = REAL_VERIFY_INPUTS({})
        selected = scope["witness_contract"]["selected_for_each_arm"]
        for arm in ("nominal", "adverse"):
            self.assertEqual(set(context.selected_by_arm[arm]),
                             {"tray_probes", "tower_bands_z_mm", "screw_contains"})
            self.assertEqual(context.selected_by_arm[arm]["screw_contains"],
                             selected["actual_screw_contains"])
            self.assertEqual(context.selected_by_arm[arm]["tray_probes"], selected["tray_probes"])
            self.assertEqual(context.selected_by_arm[arm]["tower_bands_z_mm"],
                             selected["tower_bands_z_mm"])
        self.assertEqual(context.scope_data, scope)


class ReliefOrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "068"
        # This expected contract enters only through the mock input verifier.
        selection = dict(tray_probes=('foot-base-complete-overlap', 'continuous-core', 'corner-removed-control', 'corner-preserved-control', 'legacy-base-slot', 'shaft-void', 'side-slot-void', 'far-cap-foot', 'boss-annulus', 'bus-guard-root-U14', 'bus-guard-root-U15', 'bus-guard-root-U16', 'bus-guard-root-U17'),
                         tower_bands_z_mm=[[138, 141.1], [141.1, 143.9], [143.9, 172.5], [172.5, 174.2], [174.2, 176.5], [176.5, 180.5]],
                         screw_contains="corner-removed-control")
        self.context = SimpleNamespace(
            witness_contract_sha256=digest(b"synthetic planned witness contract"),
            scope_sha256=digest(b"synthetic planned scope"),
            witness_tier="native-local-tray-material",
            selected_by_arm={"nominal": dict(selection), "adverse": dict(selection)},
            delta_tier="native-whole-tray-delta",
            expected_loss_mm3=.33380143067154877,
            delta_tolerance_mm3=1e-6,
            loss_box={"lower_mm": [29.3, 193.2, 141], "size_mm": [.8, .6, 3]},
        )
        self.events = []
        self.nominal = fresh_pair("nominal")
        self.adverse = fresh_pair("adverse")
        self.controls = {label: fresh_pair(label)
                         for label in ("disjoint", "contained-forward", "contained-reverse")}
        self.inputs = self.replace("verify_inputs", self.verify_inputs)
        self.runtime = self.replace("verify_runtime", self.verify_runtime)
        self.control = self.replace("build_distance_control", self.control_pair)
        self.build = self.replace("build_pair", self.build_pair)
        self.witnesses = self.replace("verify_protected_witnesses", self.protected_witnesses)
        self.distance = self.replace("observe_distance", self.distance_result)
        self.common = self.replace("observe_common", self.common_result)
        self.delta = self.replace("verify_arm_delta", self.arm_delta)

    def replace(self, name, callback):
        return self.enterContext(patch.object(subject, name, side_effect=callback))

    def verify_inputs(self, manifest):
        self.assertEqual(list(self.out.iterdir()), [])
        self.events.append("inputs")
        manifest["input_receipt"] = "mock-pinned-archive-and-witness-contract"
        return self.context

    def verify_runtime(self, manifest):
        self.assertEqual(self.events, ["inputs"])
        self.events.append("runtime")

    def control_pair(self, name):
        self.assertEqual(self.events[:2], ["inputs", "runtime"])
        self.events.append(name)
        return self.controls[name]

    def build_pair(self, context, arm):
        self.assertIs(context, self.context)
        self.assertEqual(self.events[:5],
                         ["inputs", "runtime", "disjoint", "contained-forward", "contained-reverse"])
        self.events.append(arm)
        return {"nominal": self.nominal, "adverse": self.adverse}[arm]

    def protected_witnesses(self, context, owners, operands, *, arm):
        self.assertIs(context, self.context)
        self.assertEqual((owners, operands), {"nominal": self.nominal, "adverse": self.adverse}[arm])
        self.events.append(f"{arm}-witnesses")
        expected = context.selected_by_arm[arm]
        return {
            "pass": True, "arm": arm, "source_sha256": context.witness_contract_sha256,
            "tier": context.witness_tier,
            "tray_probes": [{"id": name, "pass": True} for name in expected["tray_probes"]],
            "tower_bands": [{"z_mm": band, "pass": True} for band in expected["tower_bands_z_mm"]],
            "screw_contains": {"id": expected["screw_contains"], "pass": True},
            "external_bearings": [],
        }

    def arm_delta(self, context, nominal_pair, adverse_pair):
        self.assertIs(context, self.context)
        self.assertEqual((nominal_pair, adverse_pair), (self.nominal, self.adverse))
        self.assertEqual(self.events[-2:], ["adverse-witnesses", "adverse-common"])
        self.events.append("delta")
        empty = {"completed": True, "valid": True, "dimension": -1,
                 "shape_counts": {"TopAbs_COMPOUND": 1}}
        return {
            "pass": True, "source_sha256": context.scope_sha256, "tier": context.delta_tier,
            "adverse_matches_frozen": True, "loss_box": context.loss_box,
            "nominal_additions": dict(empty),
            "loss_outside_box": dict(empty),
            "loss": {"completed": True, "valid": True, "dimension": 3,
                     "volume_mm3": context.expected_loss_mm3},
        }

    def distance_result(self, owners, operands):
        pair = owners, operands
        if pair == self.controls["disjoint"]:
            return dict(distance_mm=1.0, inner_solution=False)
        if pair in (self.controls["contained-forward"], self.controls["contained-reverse"]):
            return dict(distance_mm=0.0, inner_solution=True)
        self.assertEqual(pair, self.nominal)
        self.events.append("nominal-distance")
        return dict(distance_mm=.125, inner_solution=False)

    def common_result(self, owners, operands, *, known_empty):
        pair = owners, operands
        arm = "nominal" if pair == self.nominal else "adverse"
        self.assertEqual(pair, {"nominal": self.nominal, "adverse": self.adverse}[arm])
        self.assertIs(known_empty, False)
        self.events.append(f"{arm}-common")
        return common_sample(arm), COMMON_BYTES

    def manifest(self):
        saved = json.loads((self.out / "manifest.json").read_bytes())
        self.assertIs(saved["eligible_final_verdict"], False)
        self.assertEqual(saved["stage064_analytic_gate"], "failed-not-replaced")
        return saved

    def test_source_and_runtime_failures_never_begin_native_work(self):
        for seam in ("inputs", "runtime"):
            with self.subTest(seam=seam), TemporaryDirectory() as folder:
                self.out = Path(folder) / "068"
                self.events.clear()
                with patch.object(subject, f"verify_{seam}", side_effect=ValueError(f"failed {seam}")):
                    self.assertEqual(subject.run(self.out), 1)
                self.control.assert_not_called()
                self.build.assert_not_called()
                self.distance.assert_not_called()
                self.common.assert_not_called()
                self.assertIn(f"failed {seam}", json.dumps(self.manifest()["error"]))

    def test_requires_both_containment_orders_before_target(self):
        self.distance.side_effect = [
            dict(distance_mm=1.0, inner_solution=False),
            dict(distance_mm=0.0, inner_solution=True),
            dict(distance_mm=1.0, inner_solution=False),
        ]
        self.assertEqual(subject.run(self.out), 1)
        self.build.assert_not_called()
        self.common.assert_not_called()
        self.assertEqual(self.manifest()["status"], "failed")

    def test_independent_nominal_and_adverse_pairs_preserve_raw_evidence(self):
        self.assertEqual(subject.run(self.out), 0)
        self.assertEqual(self.events, ["inputs", "runtime", "disjoint", "contained-forward",
                                       "contained-reverse", "nominal", "nominal-witnesses",
                                       "nominal-distance", "nominal-common", "adverse",
                                       "adverse-witnesses", "adverse-common", "delta"])
        self.witnesses.assert_has_calls([call(self.context, *self.nominal, arm="nominal"),
                                         call(self.context, *self.adverse, arm="adverse")])
        self.assertEqual(self.witnesses.call_count, 2)
        self.delta.assert_called_once_with(self.context, self.nominal, self.adverse)
        self.common.assert_has_calls([call(*self.nominal, known_empty=False),
                                      call(*self.adverse, known_empty=False)])
        self.assertEqual(self.common.call_count, 2)
        saved = self.manifest()
        self.assertEqual(saved["status"], "diagnostic-completed")
        for arm in ("nominal", "adverse"):
            name = f"{arm}-common.brep"
            self.assertEqual((self.out / name).read_bytes(), COMMON_BYTES)
            self.assertEqual(saved["outputs"][name], digest(COMMON_BYTES))
        nominal = json.loads((self.out / "nominal.json").read_bytes())
        self.assertIsNone(nominal["query"]["gross_mm3"])
        self.assertTrue(nominal["nominal_clearance_eligible"])

    def test_reused_operand_or_empty_witness_does_not_qualify(self):
        for defect in ("shared-operand", "empty-witness"):
            with self.subTest(defect=defect), TemporaryDirectory() as folder:
                self.out = Path(folder) / "068"
                self.events.clear()
                adverse = self.adverse
                if defect == "shared-operand":
                    self.adverse = (adverse[0], (self.nominal[1][0], adverse[1][1]))
                else:
                    self.witnesses.side_effect = None
                    self.witnesses.return_value = {"pass": True, "tray_probes": [], "tower_bands": []}
                self.assertEqual(subject.run(self.out), 1)
                self.assertEqual(self.manifest()["status"], "failed")
                self.adverse = adverse

    def test_nominal_rejects_null_without_certificate_and_bad_raw_common(self):
        for defect in ("distance", "unfinished", "mutated", "fingerprint", "nonempty"):
            with self.subTest(defect=defect), TemporaryDirectory() as folder:
                self.out = Path(folder) / "068"
                self.events.clear()
                candidate = common_sample("adverse" if defect == "nonempty" else "nominal")
                if defect == "unfinished":
                    candidate["completed"] = False
                if defect == "mutated":
                    candidate["operands_unchanged"] = [True, False]
                if defect == "fingerprint":
                    candidate["raw"]["fingerprint"] = "0" * 64
                self.distance.side_effect = ([
                    dict(distance_mm=1.0, inner_solution=False),
                    dict(distance_mm=0.0, inner_solution=True),
                    dict(distance_mm=0.0, inner_solution=True),
                    dict(distance_mm=.02, inner_solution=False),
                ] if defect == "distance" else self.distance_result)
                self.common.side_effect = lambda *unused, **options: (candidate, COMMON_BYTES)
                self.assertEqual(subject.run(self.out), 1)
                self.assertNotIn("adverse", self.events)
                self.assertEqual(self.manifest()["status"], "failed")
                if defect != "distance":
                    self.assertEqual((self.out / "nominal-common.brep").read_bytes(), COMMON_BYTES)
                    self.assertIn("query", json.loads((self.out / "nominal.json").read_bytes()))

    def test_each_arm_rejects_missing_witnesses_and_fake_external_native_seats(self):
        for arm in ("nominal", "adverse"):
            for defect in ("missing-probe", "missing-band", "missing-screw", "external-seat",
                           "wrong-source", "wrong-tier"):
                with self.subTest(arm=arm, defect=defect), TemporaryDirectory() as folder:
                    self.out = Path(folder) / "068"
                    self.events.clear()

                    def witness(context, owners, operands, *, arm):
                        report = self.protected_witnesses(context, owners, operands, arm=arm)
                        if arm != tested_arm:
                            return report
                        if defect == "missing-probe":
                            report["tray_probes"].pop()
                        elif defect == "missing-band":
                            report["tower_bands"].pop()
                        elif defect == "missing-screw":
                            report.pop("screw_contains")
                        elif defect == "external-seat":
                            report["external_bearings"] = [{"id": "dock-head-seat", "pass": True}]
                        elif defect == "wrong-source":
                            report["source_sha256"] = "0" * 64
                        else:
                            report["tier"] = "native-external-seats"
                        return report

                    tested_arm = arm
                    self.witnesses.side_effect = witness
                    self.assertEqual(subject.run(self.out), 1)
                    self.assertIn(f"{arm}-witnesses", self.events)
                    self.assertNotIn(f"{arm}-common", self.events)
                    self.assertEqual(self.manifest()["status"], "failed")
                    self.delta.assert_not_called()

    def test_missing_or_failed_native_delta_preserves_both_earlier_raw_results(self):
        for defect in ("missing", "frozen", "additions", "volume", "outside",
                       "scope", "tier", "bounds"):
            with self.subTest(defect=defect), TemporaryDirectory() as folder:
                self.out = Path(folder) / "068"
                self.events.clear()

                def delta(context, nominal_pair, adverse_pair):
                    report = self.arm_delta(context, nominal_pair, adverse_pair)
                    if defect == "missing":
                        return None
                    if defect == "frozen":
                        report["adverse_matches_frozen"] = False
                    elif defect == "additions":
                        report["nominal_additions"]["dimension"] = 3
                    elif defect == "volume":
                        report["loss"]["volume_mm3"] += 2e-6
                    elif defect == "outside":
                        report["loss_outside_box"]["valid"] = False
                    elif defect == "scope":
                        report["source_sha256"] = "0" * 64
                    elif defect == "tier":
                        report["tier"] = "descriptor-only"
                    else:
                        report["loss_box"] = {"lower_mm": [29, 193.2, 141], "size_mm": [.8, .6, 3]}
                    return report

                self.delta.side_effect = delta
                self.assertEqual(subject.run(self.out), 1)
                self.assertEqual(self.events[-3:], ["adverse-witnesses", "adverse-common", "delta"])
                saved = self.manifest()
                self.assertEqual(saved["status"], "failed")
                for arm in ("nominal", "adverse"):
                    name = f"{arm}-common.brep"
                    self.assertEqual((self.out / name).read_bytes(), COMMON_BYTES)
                    self.assertEqual(saved["outputs"][name], digest(COMMON_BYTES))

    def test_adverse_failure_preserves_completed_nominal_and_partial_raw(self):
        def sample(owners, operands, *, known_empty):
            if (owners, operands) == self.nominal:
                return self.common_result(owners, operands, known_empty=known_empty)
            return common_sample("nominal"), COMMON_BYTES

        self.common.side_effect = sample
        self.assertEqual(subject.run(self.out), 1)
        manifest = self.manifest()
        self.assertEqual(manifest["status"], "failed")
        for arm in ("nominal", "adverse"):
            name = f"{arm}-common.brep"
            self.assertEqual(manifest["outputs"][name], digest(COMMON_BYTES))
        self.assertTrue(json.loads((self.out / "nominal.json").read_bytes())["nominal_clearance_eligible"])

    def test_existing_output_stops_before_source_verification(self):
        self.out.mkdir()
        marker = self.out / "manifest.json"
        marker.write_bytes(b"previous immutable output")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.inputs.assert_not_called()
        self.runtime.assert_not_called()
        self.assertEqual(marker.read_bytes(), b"previous immutable output")

    def test_raw_report_expanded_cap_preserves_earlier_lossless_receipt(self):
        self.out.mkdir()
        manifest = {"outputs": {}, "raw_reports": {}, "raw_report_failures": {}}
        report = {"full_flags": [False, True], "child": {"brep": "kept"}}
        name = "nominal-detail.json.gz"
        subject.retain_raw_report(self.out, manifest, name, report, max_expanded_bytes=128)
        compressed = (self.out / name).read_bytes()
        expanded = gzip.decompress(compressed)
        self.assertEqual(json.loads(expanded), report)
        self.assertEqual(compressed[4:8], bytes(4))  # Deterministic gzip mtime.
        receipt = manifest["raw_reports"][name]
        self.assertEqual(receipt["expanded_bytes"], len(expanded))
        self.assertEqual(receipt["expanded_sha256"], digest(expanded))
        self.assertEqual(manifest["outputs"][name], digest(compressed))
        with self.assertRaises(ValueError):
            subject.retain_raw_report(self.out, manifest, "adverse-detail.json.gz",
                                      {"full_flags": [False] * 32}, max_expanded_bytes=128)
        self.assertFalse((self.out / "adverse-detail.json.gz").exists())
        self.assertEqual((self.out / name).read_bytes(), compressed)
        self.assertEqual(manifest["raw_report_failures"]["adverse-detail.json.gz"]["reason"],
                         "expanded-byte-limit")

    def test_terminal_manifest_overflow_fails_and_preserves_attempted_manifest(self):
        large_note = "synthetic oversized manifest metadata:" + "x" * subject.MANIFEST_RESERVE

        def oversized_inputs(manifest):
            context = self.verify_inputs(manifest)
            manifest["oversized_note"] = large_note
            return context

        self.inputs.side_effect = oversized_inputs
        self.assertEqual(subject.run(self.out), 1)
        manifest_path = self.out / "manifest.json"
        self.assertLessEqual(manifest_path.stat().st_size, subject.MANIFEST_RESERVE)
        saved = json.loads(manifest_path.read_bytes())
        self.assertEqual(saved["status"], "failed")
        self.assertIn("manifest", json.dumps(saved["error"]).lower())
        proof = saved["attempted_manifest"]
        raw = gzip.decompress((self.out / proof["path"]).read_bytes())
        self.assertEqual(len(raw), proof["expanded_bytes"])
        self.assertEqual(digest(raw), proof["expanded_sha256"])
        attempted = json.loads(raw)
        self.assertEqual(attempted["oversized_note"], large_note)
        for arm in ("nominal", "adverse"):
            name = f"{arm}-common.brep"
            self.assertEqual((self.out / name).read_bytes(), COMMON_BYTES)
            self.assertEqual(attempted["outputs"][name], digest(COMMON_BYTES))
        self.assertLessEqual(sum(path.stat().st_size for path in self.out.iterdir() if path.is_file()),
                             subject.COMPRESSED_TOTAL)
