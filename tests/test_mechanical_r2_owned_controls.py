"""Pure orchestration contracts for the 061 owned-operand experiment."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_owned_controls as subject


CASES = {
    "disjoint": (-.01, 0),
    "touching": (0, 0),
    "positive_below_pair_gate": (.00005, 5e-7),
    "positive_above_pair_gate": (.0002, 2e-6),
}


class Operand:
    def __init__(self, context, pair_id, side, penetration):
        self.context = context
        self.pair_id = pair_id
        self.side = side
        self.penetration = penetration
        self.free = context == "direct"
        self.geometry = 0 if side == "left" else 1 - penetration

    def bytes(self):
        return f"{self.side}:{self.geometry}:{self.free}".encode()


def properties(shape):
    return {"com_mm": [shape.geometry, 0, 0], "volume_mm3": 0.01}


class OwnedControlTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "061"
        self.pairs = []
        self.translated = []
        self.prepare = Mock(side_effect=self.fresh_pair)
        self.build = Mock(side_effect=self.raw_build)
        self.cast = Mock(side_effect=lambda raw: raw)
        self.query = Mock(side_effect=self.old_query)
        self.runtime = Mock()
        for name, fixture in (
                ("fresh_pair", self.prepare),
                ("serialize_operand", lambda shape: shape.bytes()),
                ("operand_state", self.operand_state),
                ("raw_build", self.build),
                ("cast_common", self.cast),
                ("move_operand", self.move_operand)):
            self.enterContext(patch.object(subject, name, fixture))
        self.enterContext(patch.object(subject.probe, "observe_common", self.query))
        self.enterContext(patch.object(subject.controls, "verify_runtime", self.runtime))

    def fresh_pair(self, context, penetration):
        pair = tuple(Operand(context, len(self.pairs), side, penetration)
                     for side in ("left", "right"))
        self.pairs.append(pair)
        owned = context == "owned"
        setup = [
            {"root_type": "TopAbs_COMPOUND", "free_before_parent": True, "free": shape.free,
             "parent_retained": owned, "child_is_same": owned,
             "geometry_before": properties(shape), "geometry_after": properties(shape)}
            for shape in pair
        ]
        return pair, setup

    @staticmethod
    def operand_state(shape):
        return {"root_type": "TopAbs_COMPOUND", "free": shape.free,
                "flags": [[shape.free, True, False]], "properties": properties(shape)}

    @staticmethod
    def raw_build(first, second):
        if first.context == "direct" and first.penetration == -.01:
            first.free = second.free = False
        return first, second

    @staticmethod
    def old_query(first, second, *, known_empty):
        if first.context == "direct" and first.penetration == -.01:
            return {"gross_mm3": None, "exceeds_pair_threshold": None,
                    "operands_unchanged": [False, False],
                    "errors": ["Operand state changed or could not be verified"]}
        expected = dict(CASES.values())[first.penetration]
        return {"gross_mm3": expected, "exceeds_pair_threshold": expected > 1e-6,
                "operands_unchanged": [True, True], "errors": []}

    def move_operand(self, shape):
        self.translated.append(shape)
        shape.geometry += 1
        return shape

    def report(self, name):
        return json.loads((self.out / name).read_text())

    def assert_raw_bytes(self, sample, expected):
        serialization = sample["serialization"]
        data = (self.out / serialization["path"]).read_bytes()
        self.assertEqual(data, expected)
        self.assertEqual(serialization["bytes"], len(data))
        self.assertEqual(serialization["sha256"], hashlib.sha256(data).hexdigest())

    def test_trace_and_old_checker_use_distinct_fresh_pairs_for_all_cases(self):
        self.assertEqual(subject.run(self.out), 0)
        self.runtime.assert_called_once()
        expected_order = [f"{context}-{name}" for context in ("direct", "owned") for name in CASES]
        self.assertEqual(len(self.pairs), 17)
        self.assertEqual(self.build.call_count, 8)
        self.assertEqual(self.cast.call_count, 8)
        self.assertEqual(self.query.call_count, 8)
        for index, (build, cast, query, name) in enumerate(zip(
                self.build.call_args_list, self.cast.call_args_list,
                self.query.call_args_list, expected_order, strict=True)):
            with self.subTest(case=name):
                trace_pair = self.pairs[2 * index]
                query_pair = self.pairs[2 * index + 1]
                self.assertEqual(build.args, trace_pair)
                self.assertEqual(cast.args, (trace_pair,))
                self.assertEqual(query.args, query_pair)
                self.assertEqual(query.kwargs, {"known_empty": trace_pair[0].penetration <= 0})
                self.assertTrue(all(a is not b for a, b in zip(trace_pair, query_pair)))
                row = self.report(f"{name}.json")
                self.assertIs(row["eligible_final_verdict"], False)
                self.assertEqual(row["query"]["operands_unchanged"],
                                 [False, False] if name == "direct-disjoint" else [True, True])
                self.assertEqual(set(row["trace"]), {"before", "post_build", "post_cast"})
                direct = name.startswith("direct-")
                for moment, samples in row["trace"].items():
                    for sample, original in zip(samples, trace_pair, strict=True):
                        free = direct and (name != "direct-disjoint" or moment == "before")
                        self.assertIs(sample["free"], free)
                        self.assert_raw_bytes(sample, f"{original.side}:{original.geometry}:{free}".encode())
                for pair_setup in (row["trace_setup"], row["query_setup"]):
                    self.assertTrue(all(x["root_type"] == "TopAbs_COMPOUND" for x in pair_setup))
                    if not direct:
                        self.assertTrue(all(x["parent_retained"] and x["child_is_same"] for x in pair_setup))
        detector = self.report("geometry-change.json")
        self.assertEqual(self.translated, [self.pairs[-1][1]])
        self.assertEqual(detector["operands_unchanged"], [True, False])
        self.assertNotEqual(detector["before"][1]["properties"], detector["after"][1]["properties"])
        manifest = self.report("manifest.json")
        self.assertEqual(manifest["status"], "controls-passed")
        self.assertIs(manifest["eligible_final_verdict"], False)
        self.assertEqual(manifest["unit_order"], [*expected_order, "geometry-change"])
        for name in (*expected_order, "geometry-change"):
            path = f"{name}.json"
            self.assertEqual(manifest["outputs"][path], hashlib.sha256((self.out / path).read_bytes()).hexdigest())

    def test_owned_setup_rejects_missing_parent_identity_and_geometry_drift(self):
        for defect in ("parent_retained", "child_is_same", "geometry_after"):
            with self.subTest(defect=defect):
                previous = self.out
                self.out = previous.with_name(defect)
                self.build.reset_mock()
                self.query.reset_mock()

                def altered_setup(context, penetration):
                    pair, setup = self.fresh_pair(context, penetration)
                    if context == "owned":
                        setup[1][defect] = (
                            {"com_mm": [99, 0, 0], "volume_mm3": 0.01}
                            if defect == "geometry_after" else False)
                    return pair, setup

                self.prepare.side_effect = altered_setup
                self.assertNotEqual(subject.run(self.out), 0)
                self.assertEqual(self.build.call_count, 4)
                self.assertEqual(self.query.call_count, 4)
                failure = self.report("owned-disjoint.json")
                self.assertIn("error", failure)
                self.assertEqual(failure["trace_setup"][1][defect], altered_value(defect))
                self.assertEqual(self.report("manifest.json")["status"], "failed")
                self.out = previous

    def test_direct_disjoint_cannot_silently_accept_mutated_operands(self):
        def silently_accept_disjoint(first, second, *, known_empty):
            if first.context == "direct" and first.penetration == -.01:
                return {"gross_mm3": 0, "exceeds_pair_threshold": False,
                        "operands_unchanged": [True, True], "errors": []}
            return self.old_query(first, second, known_empty=known_empty)

        self.query.side_effect = silently_accept_disjoint
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.query.call_count, 8)
        self.assertEqual(self.report("owned-positive_above_pair_gate.json")["query"]["gross_mm3"], 2e-6)
        report = self.report("direct-disjoint.json")
        self.assertEqual(report["query"]["gross_mm3"], 0)
        self.assertIs(report["trace"]["before"][0]["free"], True)
        self.assertIs(report["trace"]["post_build"][0]["free"], False)
        self.assertEqual(self.report("manifest.json")["status"], "failed")

    def test_unexpected_direct_non_disjoint_failure_is_retained_and_flagged(self):
        def unexpected_failure(first, second, *, known_empty):
            result = self.old_query(first, second, known_empty=known_empty)
            if first.context == "direct" and first.penetration == 0:
                result["gross_mm3"] = None
                result["errors"] = ["unexpected touching failure"]
            return result

        self.query.side_effect = unexpected_failure
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.query.call_count, 8)
        self.assertEqual(self.report("direct-touching.json")["query"]["errors"],
                         ["unexpected touching failure"])
        self.assertEqual(self.report("owned-positive_above_pair_gate.json")["query"]["gross_mm3"], 2e-6)
        self.assertEqual(self.report("manifest.json")["status"], "failed")

    def test_owned_query_rejects_numeric_drift_from_the_old_checker(self):
        def changed_volume(first, second, *, known_empty):
            result = self.old_query(first, second, known_empty=known_empty)
            if first.context == "owned" and first.penetration == .00005:
                result["gross_mm3"] = 4e-7
            return result

        self.query.side_effect = changed_volume
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.report("owned-positive_below_pair_gate.json")["query"]["gross_mm3"], 4e-7)
        self.assertEqual(self.report("manifest.json")["status"], "failed")

    def test_cast_mutation_is_distinguished_from_build_and_rejects_owned_case(self):
        def mutate_at_cast(raw):
            left, _ = raw
            if left.context == "owned" and left.penetration == -.01:
                left.free = True
            return raw

        self.cast.side_effect = mutate_at_cast
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.query.call_count, 8)
        case = self.report("owned-disjoint.json")
        self.assertIs(case["trace"]["before"][0]["free"], False)
        self.assertIs(case["trace"]["post_build"][0]["free"], False)
        self.assertIs(case["trace"]["post_cast"][0]["free"], True)
        self.assertEqual(case["query"]["gross_mm3"], 0)
        self.assertEqual(case["query"]["operands_unchanged"], [True, True])
        self.assertEqual(self.report("manifest.json")["status"], "failed")

    def test_detector_requires_a_semantic_change(self):
        self.enterContext(patch.object(subject, "move_operand", side_effect=lambda shape: shape))
        self.assertNotEqual(subject.run(self.out), 0)
        detector = self.report("geometry-change.json")
        self.assertEqual(detector["before"][1]["properties"], detector["after"][1]["properties"])
        self.assertEqual(self.report("manifest.json")["status"], "failed")

    def test_existing_directory_is_rejected_before_runtime_setup(self):
        self.out.mkdir()
        old = self.out / "manifest.json"
        old.write_text("retain prior result")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.assertEqual(old.read_text(), "retain prior result")
        self.runtime.assert_not_called()
        self.prepare.assert_not_called()


def altered_value(defect):
    if defect == "geometry_after":
        return {"com_mm": [99, 0, 0], "volume_mm3": 0.01}
    return False
