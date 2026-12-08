"""Test-first pure storage/coverage contract for the fixed PV071 coupon.

This file is prepared without local execution. Initial hosted RED must consist
of explicit absent-API assertions, not loader errors. Small real files exercise
storage only; no bytes here establish a native BREP or geometry qualification.
"""
from copy import deepcopy
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "experiments/mechanical_r2_pv_fork_mount_071.py"
BASELINE = "6a734ad39a4118c799b2bcf0a7c9aa6ab534c2aeada9fcefffef0e00c77a836c"
STAGE = "mechanical-pv-fork-mount-071"
RESERVE = 131072
MAGIC = b"PV071OPS2\n"
OWNERS = {"exterior/pv-plug-fork", "frame/lid"} | {
    f"exterior/fork-{i}-{kind}" for i in (0, 1) for kind in ("screw", "nut")}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inventory(root):
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else None
            for p in sorted(root.rglob("*"))}


def physical_bytes(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def frame_bytes(row):
    raw = encoded(row)
    return len(raw).to_bytes(4, "big") + raw + hashlib.sha256(raw).digest()


def frames(raw):
    """Independent on-disk framing observer, not a production decoder call."""
    if not raw.startswith(MAGIC):
        raise AssertionError("Missing exact PV071 ledger header")
    cursor, found, previous = len(MAGIC), [], "0" * 64
    while cursor < len(raw):
        start = cursor
        if len(raw) - cursor < 4:
            raise AssertionError("Incomplete frame prefix")
        size = int.from_bytes(raw[cursor:cursor + 4], "big")
        cursor += 4
        payload = raw[cursor:cursor + size]
        cursor += size
        checksum = raw[cursor:cursor + 32]
        cursor += 32
        if len(payload) != size or checksum != hashlib.sha256(payload).digest():
            raise AssertionError("Invalid or incomplete frame")
        row = json.loads(payload)
        if payload != encoded(row):
            raise AssertionError("Frame payload was not canonical")
        if row["frame_seq"] != len(found) or row["previous_frame_sha256"] != previous:
            raise AssertionError("Frame sequence or exact-byte chain changed")
        complete = raw[start:cursor]
        found.append((row, complete))
        previous = sha(complete)
    if cursor != len(raw):
        raise AssertionError("Unparsed ledger tail")
    return found


class EvidenceContractTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(MODULE.is_file(), "Existing 071 pure helper is missing")
        spec = importlib.util.spec_from_file_location("pv071_evidence_subject", MODULE)
        self.assertIsNotNone(spec.loader, "071 pure helper loader is unavailable")
        self.subject = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.subject
        spec.loader.exec_module(self.subject)
        # One explicit behavioral RED per method on the frozen existing helper.
        # Never call an absent attribute and mistake AttributeError for RED.
        for name in ("EvidenceStore", "compile_case_plan", "validate_coverage"):
            self.assertTrue(callable(getattr(self.subject, name, None)),
                            f"071 evidence API {name} is unimplemented; hosted RED expected")

    def store(self, root, **limits):
        return self.subject.EvidenceStore(root, source_sha256=BASELINE,
                                          attempt_id="pure-contract-071", limits=limits)

    def seed(self, store, case="C09", op="op-00"):
        ref = store.retain_blob(case, "state", b"small pure storage fixture")
        store.begin_operation(case, op, [ref])
        store.commit_operation(op, [ref])
        return ref

    def ledger(self, store, root, case="C09", state="ACTIVE"):
        selected = [s for s in store.audit()["shards"]
                    if s["case_id"] == case and s["kind"] == "operations"
                    and s["state"] == state]
        self.assertEqual(len(selected), 1)
        return root / selected[0]["path"]

    def test_32_committed_operations_are_64_frames_in_one_detail_slot(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            ref = store.retain_blob("C09", "state", b"operand")
            for i in range(32):
                op = f"op-{i:02d}"
                store.begin_operation("C09", op, [ref])
                store.commit_operation(op, [ref])
                self.assertEqual(store.require_committed(op)["state"], "COMMITTED")
            report = store.audit()
            raw = self.ledger(store, root).read_bytes()
            observed = [row for row, _ in frames(raw)]
            self.assertLessEqual(len(raw), 65536)
            self.assertEqual(len(observed), 64)
            self.assertEqual([(r["op_id"], r["phase"]) for r in observed],
                             [(f"op-{i:02d}", phase) for i in range(32)
                              for phase in ("BEGIN", "RESULT")])
            for row in observed:
                self.assertEqual(row["stage_id"], STAGE)
                self.assertEqual(row["source_sha256"], BASELINE)
                self.assertEqual(row["attempt_id"], "pure-contract-071")
                self.assertEqual(row["case_id"], "C09")
            self.assertEqual(report["detail_shards"], 1)
            self.assertEqual(report["per_case_shards"], {"C09": 1})

    def test_fsynced_current_receipts_gate_any_dependent_verdict(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            ref = store.retain_blob("C09", "state", b"operand")
            synced, real_fsync = [], os.fsync

            def observe(fd):
                real_fsync(fd)
                try:
                    synced.append(os.pread(fd, min(os.fstat(fd).st_size, 65536), 0))
                except OSError:  # Directory fsync has no readable payload.
                    pass

            with patch.object(self.subject.os, "fsync", side_effect=observe):
                store.begin_operation("C09", "held", [ref])
                current = (root / "current.json").read_bytes()
                receipt = json.loads(current)
                self.assertEqual(receipt["state"], "RUNNING")
                self.assertEqual(receipt["op_id"], "held")
                raw = self.ledger(store, root).read_bytes()
                self.assertEqual(receipt["committed_bytes"], len(raw))
                self.assertEqual(receipt["prefix_sha256"], sha(raw))
                self.assertIn(current, synced)
                self.assertIn(raw, synced)
                with self.assertRaises(ValueError):
                    store.require_committed("held")
                synced.clear()
                store.commit_operation("held", [ref])
                current = (root / "current.json").read_bytes()
                receipt = json.loads(current)
                self.assertEqual(receipt["state"], "COMMITTED")
                raw = self.ledger(store, root).read_bytes()
                self.assertEqual(receipt["committed_bytes"], len(raw))
                self.assertEqual(receipt["prefix_sha256"], sha(raw))
                self.assertIn(current, synced)
                self.assertIn(raw, synced)
                self.assertEqual(store.require_committed("held")["state"], "COMMITTED")

    def test_seal_retains_exact_raw_framed_bytes_and_the_same_logical_slot(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            self.seed(store)
            raw = self.ledger(store, root).read_bytes()
            ref = store.seal("C09")
            compressed = (root / ref["path"]).read_bytes()
            self.assertEqual(gzip.decompress(compressed), raw)
            self.assertEqual(store.read_blob(ref), raw)
            self.assertEqual(ref["expanded_sha256"], sha(raw))
            self.assertEqual(ref["sha256"], sha(compressed))
            self.assertEqual(ref["expanded_bytes"], len(raw))
            self.assertEqual(ref["compressed_bytes"], len(compressed))
            self.assertEqual(len(frames(raw)), 2)
            report = store.audit()
            self.assertEqual(report["detail_shards"], 1)
            self.assertEqual(report["per_case_shards"]["C09"], 1)
            self.assertEqual(report["shards"][0]["state"], "SEALED")

    def test_torn_and_valid_unadvertised_result_tails_are_preserved_not_promoted(self):
        for mode in ("torn", "unadvertised"):
            with self.subTest(mode=mode), TemporaryDirectory() as temp:
                root = Path(temp) / "attempt"
                store = self.store(root)
                ref = store.retain_blob("C09", "state", b"operand")
                store.begin_operation("C09", "interrupted", [ref])
                path = self.ledger(store, root)
                prefix = path.read_bytes()
                if mode == "torn":
                    tail = b'\x00\x00\x00\x05{"'
                else:
                    before = frames(prefix)[-1]
                    result = deepcopy(before[0])
                    result.update(phase="RESULT", frame_seq=result["frame_seq"] + 1,
                                  previous_frame_sha256=sha(before[1]))
                    tail = frame_bytes(result)
                with path.open("ab") as stream:
                    stream.write(tail)
                    stream.flush()
                    os.fsync(stream.fileno())
                saved = inventory(root)
                report = self.subject.EvidenceStore.recover(root, source_sha256=BASELINE)
                self.assertTrue(report["committed_prefix_valid"])
                self.assertTrue(report["incomplete"])
                self.assertFalse(report["auto_resume"])
                self.assertEqual(report["current"]["state"], "RUNNING")
                self.assertEqual(report["tail"], {"classification": mode,
                                                "bytes": len(tail), "sha256": sha(tail)})
                self.assertEqual(path.read_bytes(), prefix + tail)
                self.assertEqual(inventory(root), saved)
                with self.assertRaises(ValueError):
                    store.require_committed("interrupted")

    def test_active_sealed_summary_and_external_details_share_8_and_48_limits(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "case"
            store = self.store(root)
            ref = self.seed(store)
            self.assertEqual(store.audit()["per_case_shards"]["C09"], 1)
            store.seal("C09")
            store.begin_operation("C09", "second", [ref])
            store.commit_operation("second", [ref])
            for i in range(5):
                store.append_detail("C09", encoded({"external": i}))
            store.append_summary("C09", {"storage": "only"})
            self.assertEqual(store.audit()["per_case_shards"]["C09"], 8)
            before = inventory(root)
            with self.assertRaises(self.subject.BudgetExceeded):
                store.append_detail("C09", b'{"ninth":true}')
            self.assertEqual(inventory(root), before)
        with TemporaryDirectory() as temp:
            root = Path(temp) / "global"
            store = self.store(root)
            for case, i in itertools.product(range(6), range(8)):
                store.append_detail(f"C{case:02d}", encoded({"case": case, "row": i}))
            self.assertEqual(store.audit()["detail_shards"], 48)
            before = inventory(root)
            with self.assertRaises(self.subject.BudgetExceeded):
                store.append_summary("C06", {"forty_ninth": True})
            self.assertEqual(inventory(root), before)

    def test_rotation_charges_real_raw_gzip_index_and_current_overlap(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            cap = RESERVE + 32768
            store = self.store(root, science_bytes=cap)
            self.seed(store)
            initial = physical_bytes(root)
            terminal_bytes = sum(p.stat().st_size for p in
                                 (root / "terminal.json", root / ".terminal.json.tmp") if p.exists())
            observed, real_replace = [], os.replace

            def observe(source, destination):
                observed.append(physical_bytes(root))
                self.assertLessEqual(observed[-1], cap)
                self.assertLessEqual(observed[-1] - terminal_bytes, cap - RESERVE)
                return real_replace(source, destination)

            with patch.object(self.subject.os, "replace", side_effect=observe):
                store.seal("C09")
            self.assertTrue(observed)
            self.assertGreater(max(observed), initial)
            report = store.audit()
            self.assertEqual(report["physical_bytes"], physical_bytes(root))
            self.assertGreaterEqual(report["peak_physical_bytes"], max(observed))
            self.assertGreaterEqual(report["peak_science_bytes"], max(observed) - terminal_bytes)
            self.assertLessEqual(report["peak_science_bytes"], cap - RESERVE)
            self.assertEqual(report["terminal_physical_bytes"], terminal_bytes)
            self.assertLessEqual(report["science_bytes"], cap - RESERVE)

    def test_interrupted_index_promotion_preserves_raw_prefix_and_prior_blobs(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root, science_bytes=RESERVE + 32768)
            ref = self.seed(store)
            raw_path = self.ledger(store, root)
            raw, old_index = raw_path.read_bytes(), (root / "index.json").read_bytes()
            real_replace = os.replace

            def fail_index(source, destination):
                if Path(destination) == root / "index.json":
                    raise OSError("injected index promotion failure")
                return real_replace(source, destination)

            with patch.object(self.subject.os, "replace", side_effect=fail_index):
                with self.assertRaises(OSError):
                    store.seal("C09")
            self.assertEqual(raw_path.read_bytes(), raw)
            self.assertEqual((root / "index.json").read_bytes(), old_index)
            self.assertEqual(store.read_blob(ref), b"small pure storage fixture")
            recovered = self.subject.EvidenceStore.recover(root, source_sha256=BASELINE)
            self.assertTrue(recovered["committed_prefix_valid"])
            self.assertTrue(recovered["incomplete"])
            self.assertFalse(recovered["auto_resume"])

    def test_reserved_terminal_survives_fsync_fault_without_claiming_native_success(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            cap = RESERVE + 32768
            store = self.store(root, science_bytes=cap)
            self.assertTrue((root / "terminal.json").is_file())
            ref = store.retain_blob("C03", "state", b"prior retained bytes")
            real_fsync, called = os.fsync, []

            def fail_once(fd):
                if not called:
                    called.append(True)
                    raise OSError("injected fsync failure")
                return real_fsync(fd)

            with patch.object(self.subject.os, "fsync", side_effect=fail_once):
                with self.assertRaises(OSError):
                    store.retain_blob("C04", "diagnostic", b"interrupted new bytes")
            terminal = store.finish("incomplete", "injected fsync failure")
            retained = (root / "terminal.json").read_bytes()
            self.assertLessEqual(len(retained), 8192)
            self.assertEqual(json.loads(retained), terminal)
            self.assertEqual(terminal["terminal_reservation_bytes"], RESERVE)
            self.assertEqual(terminal["status"], "incomplete")
            self.assertEqual(store.read_blob(ref), b"prior retained bytes")
            self.assertFalse(terminal["native_qualified"])
            self.assertFalse(terminal["whole_hardware_qualified"])
            self.assertFalse(terminal["whole_vehicle_qualified"])
            self.assertLessEqual(physical_bytes(root), cap)

    def test_shared_blob_counts_physical_per_case_aggregate_and_logical_bytes(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            raw = b"same exact payload" * 3
            refs = [store.retain_blob(case, "state", raw)
                    for case in ("C03", "C08", "C03")]
            self.assertEqual(refs[0], refs[1])
            self.assertEqual(refs[1], refs[2])
            report = store.audit()
            self.assertEqual(report["blob_count"], 1)
            self.assertEqual(report["unique_compressed_bytes"],
                             (root / refs[0]["path"]).stat().st_size)
            self.assertEqual(report["aggregate_unique_expanded_bytes"], len(raw))
            self.assertEqual(report["per_case_unique_expanded_bytes"],
                             {"C03": len(raw), "C08": len(raw)})
            self.assertEqual(report["logical_reference_count"], 3)
            self.assertEqual(report["logical_expanded_bytes"], 3 * len(raw))
            self.assertEqual(report["detail_shards"], 0)

    def test_tighter_expansion_caps_charge_shared_payload_once_per_case(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root, case_expanded_bytes=32, aggregate_expanded_bytes=48)
            ref = store.retain_blob("C03", "state", b"a" * 24)
            store.retain_blob("C08", "state", b"a" * 24)
            before = inventory(root)
            with self.assertRaises(self.subject.BudgetExceeded):
                store.retain_blob("C08", "state", b"b" * 16)
            self.assertEqual(inventory(root), before)
            store.retain_blob("C04", "state", b"c" * 24)
            before = inventory(root)
            with self.assertRaises(self.subject.BudgetExceeded):
                store.retain_blob("C05", "state", b"d")
            self.assertEqual(inventory(root), before)
            self.assertEqual(store.read_blob(ref), b"a" * 24)

    def test_corrupt_raw_and_escaping_or_unknown_blob_references_are_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            ref = store.retain_blob("C03", "state", b"authentic bytes")
            for field, value in (("path", "../outside.gz"), ("sha256", "0" * 64),
                                 ("expanded_sha256", "f" * 64), ("kind", "operation-detail")):
                forged = {**ref, field: value}
                with self.subTest(field=field), self.assertRaises(ValueError):
                    store.read_blob(forged)
            path = root / ref["path"]
            path.write_bytes(path.read_bytes() + b"unowned trailing bytes")
            with self.assertRaises(ValueError):
                store.read_blob(ref)
            with self.assertRaises(ValueError):
                self.subject.EvidenceStore.recover(root, source_sha256=BASELINE)

    def test_cycles_unknown_source_and_operation_blob_relabeling_write_nothing(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            with self.assertRaises(ValueError):
                self.subject.EvidenceStore(root, source_sha256="0" * 64,
                                          attempt_id="pure-contract-071")
            self.assertFalse(root.exists())
            store = self.store(root)
            first = store.retain_blob("C03", "state", b"first graph node")
            second = store.retain_blob("C03", "state", b"second graph node", links=[first])
            before = inventory(root)
            cyclic = {"label": "cycle"}
            cyclic["self"] = cyclic
            with self.assertRaises(ValueError):
                store.append_summary("C03", cyclic)
            # Real retained nodes: self-edge and A->B->A are never admitted.
            # Existing node metadata is immutable even when raw bytes dedup.
            for links in ([first], [second]):
                with self.subTest(links=links), self.assertRaises(ValueError):
                    store.retain_blob("C03", "state", b"first graph node", links=links)
            with self.assertRaises(ValueError):
                store.retain_blob("C09", "operation-detail", b'{"phase":"RESULT"}')
            self.assertEqual(inventory(root), before)

    def test_oversize_refusal_happens_before_any_write_and_keeps_prior_evidence(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root, science_bytes=RESERVE + 32768,
                               gzip_bytes=256, detail_expanded_bytes=1024)
            ref = store.retain_blob("C03", "state", b"prior")
            noisy = b"".join(hashlib.sha256(str(i).encode()).digest() for i in range(32))
            for action in (
                lambda: store.retain_blob("C03", "state", noisy),
                lambda: store.append_detail("C03", encoded({"large": "x" * 1024})),
                lambda: store.begin_operation("C09", "x" * 65536, [ref]),
            ):
                before = inventory(root)
                with self.subTest(action=action), self.assertRaises((ValueError,
                                                                    self.subject.BudgetExceeded)):
                    action()
                self.assertEqual(inventory(root), before)
            self.assertEqual(store.read_blob(ref), b"prior")

    def test_operation_replay_unknown_case_and_missing_result_cannot_gain_credit(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            ref = store.retain_blob("C09", "state", b"operand")
            with self.assertRaises(ValueError):
                store.begin_operation("C10", "unknown", [ref])
            store.begin_operation("C09", "one", [ref])
            with self.assertRaises(ValueError):
                store.begin_operation("C09", "two", [ref])
            with self.assertRaises(ValueError):
                store.commit_operation("missing", [ref])
            with self.assertRaises(ValueError):
                store.require_committed("one")
            store.commit_operation("one", [ref])
            with self.assertRaises(ValueError):
                store.commit_operation("one", [ref])
            with self.assertRaises(ValueError):
                store.begin_operation("C09", "one", [ref])

    def test_recovery_rejects_corrupt_committed_prefix_and_foreign_current_generation(self):
        for mutation in ("prefix", "generation"):
            with self.subTest(mutation=mutation), TemporaryDirectory() as temp:
                root = Path(temp) / "attempt"
                store = self.store(root)
                self.seed(store)
                if mutation == "prefix":
                    path = self.ledger(store, root)
                    raw = bytearray(path.read_bytes())
                    raw[len(MAGIC) + 5] ^= 1
                    path.write_bytes(raw)
                else:
                    path = root / "current.json"
                    current = json.loads(path.read_bytes())
                    current["index_generation"] += 1
                    path.write_bytes(encoded(current))
                saved = inventory(root)
                with self.assertRaises(ValueError):
                    self.subject.EvidenceStore.recover(root, source_sha256=BASELINE)
                self.assertEqual(inventory(root), saved)

    def test_limit_overrides_only_tighten_and_cannot_spend_terminal_reserve(self):
        forbidden = ({"science_bytes": 8388609}, {"gzip_bytes": 4194305},
                     {"detail_expanded_bytes": 65537}, {"case_shards": 9},
                     {"total_shards": 49}, {"case_expanded_bytes": 33554433},
                     {"aggregate_expanded_bytes": 100663297},
                     {"science_bytes": RESERVE}, {"terminal_reserved_bytes": 0},
                     {"science_bytes": True}, {"unreviewed_limit": 1})
        with TemporaryDirectory() as temp:
            for i, limits in enumerate(forbidden):
                root = Path(temp) / str(i)
                with self.subTest(limits=limits), self.assertRaises(ValueError):
                    self.store(root, **limits)
                self.assertFalse(root.exists())

    def test_real_source_compiler_conserves_59_19_6_64_and_rejects_missing_duplicates(self):
        source = self.subject.verified_source(
            (ROOT / "configs/mechanical-r2/system-placement-056-freeze.json").read_bytes(),
            (ROOT / "results/mechanical-r2/056-run-01/design.json").read_bytes())
        candidate, receipt = self.subject.relocate(source)
        before = [sha(encoded(v)) for v in (source, candidate, receipt)]
        plan = self.subject.compile_case_plan(source, candidate, receipt)
        closure = json.loads((ROOT / "research/evidence/mechanical-pv-fork-mount-071/"
                              "preregistration/source-closure.json").read_bytes())
        self.assertEqual(plan["stage_id"], STAGE)
        self.assertEqual(plan["source_sha256"], BASELINE)
        self.assertEqual(plan["candidate_sha256"], sha(encoded(candidate)))
        self.assertEqual(set(plan["owners"]), OWNERS)
        self.assertEqual(len(plan["owners"]), 6)
        self.assertEqual(plan["changes"], receipt["changes"])
        self.assertEqual(len(plan["changes"]), 19)
        features = plan["lid_features"]
        self.assertEqual(len(features), 59)
        self.assertEqual({(r["group"], r["index"]) for r in features},
                         {("union", i) for i in range(19)} | {("cuts", i) for i in range(40)})
        independent = {(r["group"], r["index"]): r
                       for r in closure["roi"]["all_lid_features"]}
        for row in features:
            expected = independent[row["group"], row["index"]]
            self.assertEqual(row["source_sha256"], expected["canonical_subrecord_sha256"])
            self.assertEqual(row["original_bounds_rational"], expected["exact_binary64_rational"])
            included = ((row["group"] == "union" and row["index"] in (8, 9)) or
                        (row["group"] == "cuts" and row["index"] in (15, 16, 17, 18)))
            self.assertEqual(row["included_original"], included)
            self.assertEqual(row["included_candidate"], included)
            if not included:
                self.assertEqual(row["original_exclusion_witnesses"], expected["exclusion_witnesses"])
                self.assertEqual(row["candidate_exclusion_witnesses"], expected["exclusion_witnesses"])
        corners = plan["stack_rows"]
        keys = {(r["arm"], r["bolt"], F(r["head_D_mm"]), F(r["head_H_mm"]),
                 F(r["nut_AF_mm"]), F(r["nut_h_mm"])) for r in corners}
        self.assertEqual(len(corners), 64)
        self.assertEqual(keys, set(itertools.product(
            ("N", "P"), (0, 1), (F("5.32"), F("5.50")),
            (F("2.86"), F("3")), (F("5.32"), F("5.50")), (F("2.15"), F("2.4")))))
        for row in corners:
            height = F(row["nut_h_mm"])
            self.assertEqual(F(row["engagement_mm"]), height)
            self.assertEqual(F(row["projection_mm"]), 4 - height)
            self.assertEqual(row["initial_engagement_pass"], height == F("2.4"))
        valid = self.subject.validate_coverage(plan)
        self.assertTrue(valid["complete"])
        self.assertFalse(valid["native_qualified"])
        self.assertEqual([sha(encoded(v)) for v in (source, candidate, receipt)], before)
        self.assertEqual(sha(encoded(self.subject.restore(candidate, receipt))), BASELINE)
        for key in ("owners", "changes", "lid_features", "stack_rows"):
            for mode in ("missing", "duplicate"):
                changed = deepcopy(plan)
                if mode == "missing":
                    changed[key].pop()
                else:
                    changed[key][-1] = deepcopy(changed[key][0])
                with self.subTest(key=key, mode=mode), self.assertRaises(ValueError):
                    self.subject.validate_coverage(changed)
        changed = deepcopy(source)
        changed["stage"] = "unknown source"
        with self.assertRaises(ValueError):
            self.subject.compile_case_plan(changed, candidate, receipt)

    def test_storage_completion_does_not_qualify_native_geometry_or_vehicle(self):
        before = {name for name in sys.modules if name == "OCP" or name.startswith("OCP.")
                  or name == "build123d" or name.startswith("build123d.")}
        with TemporaryDirectory() as temp:
            root = Path(temp) / "attempt"
            store = self.store(root)
            # Storage can retain arbitrary bytes; calling them BREP is not an
            # observed valid native shape and cannot earn geometry credit.
            ref = store.retain_blob("C03", "brep", b"not a native BREP")
            self.assertEqual(store.read_blob(ref), b"not a native BREP")
            terminal = store.finish("completed", "pure storage fixture only")
            self.assertTrue(terminal["storage_valid"])
            for key in ("native_qualified", "whole_hardware_qualified", "whole_vehicle_qualified"):
                self.assertFalse(terminal[key])
            self.assertLessEqual((root / "terminal.json").stat().st_size, 8192)
        after = {name for name in sys.modules if name == "OCP" or name.startswith("OCP.")
                 or name == "build123d" or name.startswith("build123d.")}
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
