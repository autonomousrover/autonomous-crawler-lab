"""Pure contract controls for prospective PV fork coupon 071.

These tests do not import CAD, build geometry or qualify a continuous native
sweep. Run on the reviewed hosted software route, never as a local CAD job.
"""
from copy import deepcopy
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "experiments/mechanical_r2_pv_fork_mount_071.py"
BASELINE = "6a734ad39a4118c799b2bcf0a7c9aa6ab534c2aeada9fcefffef0e00c77a836c"
FORK = "exterior/pv-plug-fork"
LID = "frame/lid"
HARDWARE = tuple(f"exterior/fork-{i}-{kind}" for i in range(2)
                 for kind in ("screw", "nut"))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def at(value, path):
    for item in path:
        value = value[item]
    return value


def replace(value, path, original):
    target = at(value, path[:-1])
    target[path[-1]] = deepcopy(original)


def allowed_records():
    # Independent semantic change boundary, not an implementation-generated list.
    paths = [("instances", FORK)]
    paths += [("instances", key, "xyz") for key in HARDWARE]
    paths += [("instances", LID, "union", i, "xyz") for i in (8, 9)]
    paths += [("instances", LID, "cuts", i, "xyz") for i in (15, 16, 17, 18)]
    paths += [("mounts", i, "axis_mm") for i in (126, 127)]
    paths += [("contacts", i, "region", "xyz") for i in range(1376, 1382)]
    return paths


class ContractTests(unittest.TestCase):
    def setUp(self):
        # An absent implementation is an explicit behavioral RED, not an import
        # error or a production stub written before the first observed RED.
        self.assertTrue(MODULE.is_file(),
                        "071 pure contract is unimplemented; hosted RED expected")
        spec = importlib.util.spec_from_file_location("pv071_contract_subject", MODULE)
        self.subject = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.subject
        spec.loader.exec_module(self.subject)

    def source(self):
        frozen = (ROOT / "configs/mechanical-r2/system-placement-056-freeze.json").read_bytes()
        emitted = (ROOT / "results/mechanical-r2/056-run-01/design.json").read_bytes()
        return self.subject.verified_source(frozen, emitted)

    def test_strict_json_rejects_duplicate_keys_and_nonfinite_numbers(self):
        for blob in (b'{"a":1,"a":2}', b'{"a":{"x":0,"x":1}}',
                     b'{"a":NaN}', b'{"a":Infinity}', b'{"a":-Infinity}',
                     b'{"a":1e999}'):
            with self.subTest(blob=blob), self.assertRaises(ValueError):
                self.subject.strict_json(blob)
        self.assertEqual(self.subject.strict_json(b'{"label":"\\u00b1","x":1.5}'),
                         {"label": "±", "x": 1.5})

    def test_source_authentication_accepts_both_historical_serializations(self):
        design = self.source()
        self.assertEqual(digest(design), BASELINE)
        self.assertEqual(len(design["instances"]), 3402)
        self.assertEqual(len(design["mounts"]), 148)
        self.assertEqual(len(design["contacts"]), 1448)

    def test_source_authentication_rejects_raw_hash_drift(self):
        frozen = (ROOT / "configs/mechanical-r2/system-placement-056-freeze.json").read_bytes()
        emitted = (ROOT / "results/mechanical-r2/056-run-01/design.json").read_bytes()
        # Equivalent JSON is still a different immutable raw source.
        for first, second in ((frozen + b" ", emitted), (frozen, emitted + b" ")):
            with self.subTest(changed_first=first != frozen), self.assertRaises(ValueError):
                self.subject.verified_source(first, second)

    def test_relocation_conserves_every_unlisted_record_and_source_input(self):
        source = self.source()
        before = digest(source)
        candidate, receipt = self.subject.relocate(source)
        self.assertEqual(digest(source), before)
        self.assertIsNot(candidate, source)
        self.assertNotEqual(digest(candidate), before)
        restored_boundary = deepcopy(candidate)
        for path in allowed_records():
            replace(restored_boundary, path, at(source, path))
        self.assertEqual(digest(restored_boundary), BASELINE)
        self.assertEqual(receipt["source_sha256"], BASELINE)
        self.assertEqual(receipt["candidate_sha256"], digest(candidate))
        self.assertFalse(receipt["whole_vehicle_qualified"])

    def test_relocation_preserves_upper_world_material_recipe(self):
        source = self.source()
        candidate, _ = self.subject.relocate(source)
        original, changed = (d["instances"][FORK] for d in (source, candidate))
        self.assertEqual(changed["xyz"], [131, 139, 210])
        self.assertEqual(changed["size"], [24, 16.5, 3])
        self.assertEqual(len(changed["union"]), 3)
        self.assertEqual(len(changed["cuts"]), 6)
        for name, count in (("union", 3), ("cuts", 4)):
            for index in range(count):
                old, new = original[name][index], changed[name][index]
                old_world = [a + b for a, b in zip(original["xyz"], old["xyz"])]
                new_world = [a + b for a, b in zip(changed["xyz"], new["xyz"])]
                self.assertEqual(new_world, old_world)
                self.assertEqual({k: v for k, v in new.items() if k != "xyz"},
                                 {k: v for k, v in old.items() if k != "xyz"})
        self.assertEqual(changed["cuts"][4]["xyz"][:2], [2.75, 10.25])
        self.assertEqual(changed["cuts"][5]["xyz"][:2], [17.75, 10.25])
        for index in (4, 5):
            self.assertEqual(changed["cuts"][index]["size"], original["cuts"][index]["size"])
            self.assertEqual(changed["cuts"][index]["xyz"][2], original["cuts"][index]["xyz"][2])

    def test_relocation_moves_only_matching_axes_hardware_and_contact_regions(self):
        source = self.source()
        candidate, _ = self.subject.relocate(source)
        for row, target in zip((126, 127), ([135.5, 151], [150.5, 151])):
            self.assertEqual(candidate["mounts"][row]["axis_mm"], target)
        for path in allowed_records()[1:]:
            old, new = at(source, path), at(candidate, path)
            self.assertEqual(new, [old[0] - 4, old[1] + 7.5, *old[2:]])
        self.assertEqual(candidate["exterior"]["bearings"][28:30],
                         source["exterior"]["bearings"][28:30])
        self.assertEqual(len(candidate["instances"][LID]["union"]), 19)
        self.assertEqual(len(candidate["instances"][LID]["cuts"]), 40)

    def test_exact_restoration_recovers_canonical_source_and_rejects_changed_candidate(self):
        source = self.source()
        candidate, receipt = self.subject.relocate(source)
        recovered = self.subject.restore(candidate, receipt)
        self.assertEqual(digest(recovered), BASELINE)
        self.assertEqual(recovered, source)
        candidate["instances"][FORK]["size"][0] += 1
        with self.assertRaises(ValueError):
            self.subject.restore(candidate, receipt)

    def test_relocation_rejects_full_source_drift_even_outside_coupon(self):
        source = self.source()
        source["stage"] = "unreviewed-source"
        with self.assertRaises(ValueError):
            self.subject.relocate(source)

    def test_nominal_pose_and_inclusive_terminal_plane(self):
        pose = self.subject.guided_pose("N", 0, F(47))
        self.assertEqual(pose["screw_xy"], [F("135.5"), F(151)])
        self.assertEqual(pose["shank_z"], [F(250), F(260)])
        self.assertTrue(pose["tip_reached_plane"])
        self.assertFalse(pose["continuous_qualified"])
        self.assertFalse(self.subject.guided_pose("N", 0, F(47) - F(1, 10**9))["tip_reached_plane"])

    def test_coupled_path_has_exact_signed_breakpoints_and_fixed_frames(self):
        for t, g in ((0, F(0)), (4, F(0)), (7, F(1, 20)),
                     (10, F(1, 20)), (11, F(3, 5)), (47, F(3, 5))):
            with self.subTest(t=t):
                pose = self.subject.guided_pose("P", 1, F(t))
                self.assertEqual(pose["screw_xy"], [F("150.5"), F(151) - F(1, 20) - g])
                self.assertEqual(pose["fork_xy"], [F("150.5"), F(151) + F(1, 10)])
                self.assertEqual(pose["nut_xy"], [F("150.5"), F(151) - F(1, 20)])
                self.assertEqual(pose["lid_xy"], [F("150.5"), F(151)])
                self.assertEqual(pose["g"], g)
        # Interior values catch endpoint-only lookup masquerading as a path.
        self.assertEqual(self.subject.guided_pose("P", 0, F(11, 2))["g"], F(1, 40))
        self.assertEqual(self.subject.guided_pose("P", 0, F(21, 2))["g"], F(13, 40))

    def test_last_tip_tangencies_still_enforce_each_engaged_member(self):
        for t, active in ((4, (True, True, True)), (7, (False, True, True)),
                          (10, (False, False, True)), (11, (False, False, False))):
            with self.subTest(t=t):
                pose = self.subject.guided_pose("P", 0, F(t))
                result = self.subject.guidance_check(pose)
                self.assertEqual(tuple(result[k] for k in ("thread_active", "lid_active", "fork_active")), active)
                self.assertTrue(result["guidance_pass"])
        at7 = self.subject.guidance_check(self.subject.guided_pose("P", 0, F(7)))
        at10 = self.subject.guidance_check(self.subject.guided_pose("P", 0, F(10)))
        self.assertEqual(at7["lid_radial_margin_mm"], F(3, 20))
        self.assertEqual(at10["fork_radial_margin_mm"], F(1, 20))

    def test_eccentric_thread_is_rejected_independently_of_any_contact_mask(self):
        pose = self.subject.guided_pose("N", 1, F(0))
        pose["screw_xy"][0] += F(3, 4)
        result = self.subject.guidance_check(pose)
        self.assertFalse(result["thread_axis_coincident"])
        self.assertFalse(result["guidance_pass"])
        pose = self.subject.guided_pose("N", 1, F(8))
        pose["screw_xy"][0] += F(3, 10)
        result = self.subject.guidance_check(pose)
        self.assertEqual(result["fork_radial_margin_mm"], -F(1, 20))
        self.assertFalse(result["guidance_pass"])

    def test_minimum_nut_fails_inherited_initial_engagement_without_rejecting_release(self):
        pose = self.subject.guided_pose("N", 0, F(0))
        minimum = self.subject.guidance_check(pose, nut_height_mm=F("2.15"))
        nominal = self.subject.guidance_check(pose, nut_height_mm=F("2.4"))
        self.assertEqual(minimum["initial_engagement_mm"], F("2.15"))
        self.assertFalse(minimum["initial_engagement_pass"])
        self.assertTrue(nominal["initial_engagement_pass"])
        self.assertEqual(minimum["projection_mm"], F("1.85"))
        self.assertFalse(minimum["whole_hardware_qualified"])
        self.assertTrue(self.subject.guidance_check(
            self.subject.guided_pose("P", 0, F(11)))["guidance_pass"])

    def test_pose_rejects_unknown_frames_axes_ranges_and_nonfinite_travel(self):
        for arm, bolt, travel in (("X", 0, 0), ("N", 2, 0), ("N", True, 0),
                                  ("N", 0, -1), ("N", 0, 48),
                                  ("N", 0, float("nan")), ("N", 0, float("inf"))):
            with self.subTest(args=(arm, bolt, travel)), self.assertRaises(ValueError):
                self.subject.guided_pose(arm, bolt, travel)

    def test_bounded_journal_retains_original_bytes_and_compact_terminal_reference(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            journal = self.subject.Journal(root)
            row = {"operator": "synthetic-control", "measured_mm3": None,
                   "error": "synthetic native failure", "operands": ["a", "b"]}
            ref = journal.append("C00", row)
            compressed = (root / ref["path"]).read_bytes()
            raw = gzip.decompress(compressed)
            self.assertEqual(json.loads(raw), row)
            self.assertEqual(ref["sha256"], hashlib.sha256(compressed).hexdigest())
            self.assertEqual(ref["expanded_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(ref["compressed_bytes"], len(compressed))
            self.assertEqual(ref["expanded_bytes"], len(raw))
            journal.finish("incomplete", "synthetic-control-only")
            terminal = (root / "manifest.json").read_bytes()
            self.assertLessEqual(len(terminal), 8192)
            summary = json.loads(terminal)
            self.assertEqual(summary["status"], "incomplete")
            self.assertFalse(summary["whole_hardware_qualified"])
            self.assertTrue((root / summary["index"]["path"]).is_file())
            self.assertEqual((root / ref["path"]).read_bytes(), compressed)

    def test_journal_overflow_keeps_prior_raw_and_never_lifts_budgets(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            journal = self.subject.Journal(root, science_limit_bytes=131072 + 16384)
            ref = journal.append("C00", {"observed": "first"})
            first = (root / ref["path"]).read_bytes()
            # Deterministic high-entropy hex stays under the 64 KiB row cap,
            # but compressed data alone exceeds the 16 KiB unreserved budget.
            row = {"large": "".join(hashlib.sha256(str(i).encode()).hexdigest()
                                      for i in range(900))}
            raw = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
            self.assertLess(len(raw), 65536)
            self.assertGreater(len(gzip.compress(raw, mtime=0)), 16384)
            with self.assertRaises(self.subject.BudgetExceeded):
                journal.append("C01", row)
            journal.finish("incomplete", "budget-exceeded; C01 unreached")
            self.assertEqual((root / ref["path"]).read_bytes(), first)
            self.assertLessEqual((root / "manifest.json").stat().st_size, 8192)
        for increased in (131072, 8 * 1024 * 1024 + 1,):
            with TemporaryDirectory() as temp, self.assertRaises(ValueError):
                self.subject.Journal(Path(temp), science_limit_bytes=increased)

    def test_journal_rechecks_retained_raw_before_publishing_terminal(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            journal = self.subject.Journal(root)
            ref = journal.append("C00", {"observed": "original"})
            path = root / ref["path"]
            path.write_bytes(path.read_bytes() + b"corruption")
            with self.assertRaises(ValueError):
                journal.finish("incomplete", "must-not-credit-mutated-raw")
            self.assertTrue(path.is_file())

    def test_journal_counts_reused_blob_once_physically_and_twice_logically(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            journal = self.subject.Journal(root)
            row = {"observed": "shared immutable synthetic row"}
            first = journal.append("C00", row)
            second = journal.append("C01", row)
            self.assertEqual(first["path"], second["path"])
            journal.finish("incomplete", "synthetic-dedup-control")
            terminal = json.loads((root / "manifest.json").read_bytes())
            index = json.loads((root / terminal["index"]["path"]).read_bytes())
            self.assertEqual(index["physical_blob_count"], 1)
            self.assertEqual(index["logical_reference_count"], 2)
            self.assertEqual(index["unique_compressed_bytes"], first["compressed_bytes"])
            self.assertEqual(index["logical_expanded_bytes"], 2 * first["expanded_bytes"])
            self.assertEqual(index["aggregate_unique_expanded_bytes"], first["expanded_bytes"])

    def test_journal_rejects_unknown_case_nonfinite_and_path_escape(self):
        with TemporaryDirectory() as temp:
            journal = self.subject.Journal(Path(temp))
            for case, row in (("../C00", {"x": 1}), ("C10", {"x": 1}),
                              ("C00", {"x": float("nan")})):
                with self.subTest(case=case, row=row), self.assertRaises(ValueError):
                    journal.append(case, row)


if __name__ == "__main__":
    unittest.main()
