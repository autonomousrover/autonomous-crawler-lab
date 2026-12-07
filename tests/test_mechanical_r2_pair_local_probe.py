"""Pure acceptance fixtures for the bounded 063 pair-local diagnostic."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_pair_local_probe as subject


KEYS = (("harness/cut-118", 3), ("tack/cut-118-2", 0))
DELTA = [-32, -40, -79]
UNCERTIFIED = "Unbounded volume or empty result without certified separation/contact"
RESULT_FINGERPRINT = hashlib.sha256(b"invalid BREP").hexdigest()
COMPOUND_TYPE = "TopAbs_ShapeEnum.TopAbs_COMPOUND"
INVALID = {"gross_mm3": None, "errors": ["ValueError: Invalid raw OCCT Common"],
           "exceeds_pair_threshold": None, "operands_unchanged": [True, True],
           "raw_dimension": 3, "raw_result_type": COMPOUND_TYPE,
           "raw": {"valid": False, "fingerprint": RESULT_FINGERPRINT,
                   "shape_counts": {"TopAbs_COMPOUND": 1, "TopAbs_SOLID": 1}}}


def shape_state(name, com, free):
    return {
        "root_type": "TopAbs_SOLID", "free": free, "flags": [[free, True]],
        "sha256": hashlib.sha256(name.encode()).hexdigest(),
        "properties": {"valid": True, "volume_mm3": 1, "com_mm": com,
                       "bounds_mm": [com, [value + 1 for value in com]],
                       "central_inertia_mm5": [[1 / 6, 0, 0], [0, 1 / 6, 0], [0, 0, 1 / 6]]},
    }


def placement(delta):
    return {"pass": True, "valid": True, "requested_translation": True, "shared_topology": True,
            "exact_inverse": True, "input_unchanged": True, "datum_mm": delta,
            "residual": {"volume_mm3": 0, "centre_mm": 0, "bounds_mm": 0, "inertia_mm5": 0},
            "limits": {"volume_mm3": 1e-7, "centre_mm": 1e-6, "bounds_mm": 1e-6, "inertia_mm5": 1e-7}}


class PairLocalProbeTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "063"
        self.design = {"design": "fixture"}
        # Reverse the synthetic record to catch hardcoded query order.
        self.order = [list(key) for key in reversed(KEYS)]
        self.history = {"errors": [{"pair": self.order, "error": "Invalid OCCT common result"}],
                        "native_pairs": []}
        self.original = ("source-jacket", "source-tack")
        self.local = ("local-jacket", "local-tack")
        self.com = {self.original[0]: [31, 40, 79], self.original[1]: [32, 40, 79],
                    self.local[0]: [-1, 0, 0], self.local[1]: [0, 0, 0]}
        self.frees = {self.original[0]: False, self.original[1]: True,
                      self.local[0]: False, self.local[1]: True}
        self.setup = [
            {"key": list(key), "owner_retained": True, "child_is_same": True,
             "owner_matches_frozen": True, "placement_verified": True,
             "count": key[1] + 1, "root_type": "TopAbs_SOLID", "free": self.frees[operand]}
            for key, operand in zip(KEYS, self.original, strict=True)
        ]
        self.archive = {
            "status": "source-diagnostic-completed", "recorded_native": self.history["errors"][0],
            "source_argument_order": self.order, "operands_state_verified_unchanged": True,
            "numerical_conclusion_eligible": False, "eligible_final_verdict": False,
            "before": [self.inspect_state(name) for name in reversed(self.original)],
            "after": [self.inspect_state(name) for name in reversed(self.original)],
            "query": INVALID,
        }
        for sample in self.archive["before"] + self.archive["after"]:
            sample["sha256"] = "1" * 64  # independent prior-run serialization is not a mutation oracle
        self.load_archive = self.enterContext(patch.object(subject, "load_archived_global",
                                                          return_value=self.archive))
        self.verify = self.enterContext(patch.object(subject.source, "verify_inputs",
                                                     return_value=(self.design, self.history)))
        self.analytic = self.enterContext(patch.object(subject.source, "run_analytic_controls", return_value={}))
        self.check_analytic = self.enterContext(patch.object(subject.source, "check_analytic_controls"))
        self.construct = self.enterContext(patch.object(subject.source, "construct_source_pair",
                                                        return_value=(self.original, self.setup)))
        self.state = self.enterContext(patch.object(subject, "operand_state", side_effect=self.inspect_state))
        self.pose = self.enterContext(patch.object(subject.support, "pose", return_value="verified translation"))
        self.locate = self.enterContext(patch.object(subject.support, "locate", side_effect=self.relocate))
        self.query = self.enterContext(patch.object(subject.source.probe, "observe_common", side_effect=self.observe))
        self.serializer = self.enterContext(patch.object(subject, "serialize_result", return_value=b"invalid BREP"))

    def inspect_state(self, shape):
        return shape_state(shape, self.com[shape], self.frees[shape])

    def relocate(self, shape, transform, delta):
        self.assertEqual(transform, "verified translation")
        self.assertEqual(list(delta), DELTA)
        return self.local[self.original.index(shape)], placement(list(delta))

    def observe(self, first, second, *, known_empty, retained):
        self.assertEqual((first, second), tuple(reversed(self.local)))
        self.assertIs(known_empty, False)
        self.assertEqual(retained, [])
        retained.append("raw Common")
        return INVALID

    def report(self, name="pair-local.json"):
        return json.loads((self.out / name).read_bytes())

    def test_one_local_query_verified_against_archive_and_exact_raw_bytes_retained(self):
        self.assertEqual(subject.run(self.out), 0)
        self.verify.assert_called_once()
        self.load_archive.assert_called_once()
        self.analytic.assert_called_once()
        self.check_analytic.assert_called_once_with({})
        self.construct.assert_called_once_with(self.design, *KEYS)
        self.assertEqual(list(self.pose.call_args.args[0]), DELTA)
        self.assertEqual(self.locate.call_count, 2)
        self.query.assert_called_once()
        self.serializer.assert_called_once_with("raw Common")

        row = self.report()
        self.assertEqual(row["source_argument_order"], self.order)
        self.assertEqual(row["delta_mm"], DELTA)
        self.assertEqual(row["original_before"], row["original_after_placement"])
        self.assertEqual(row["original_before"], row["original_after_query"])
        self.assertEqual(row["local_before"], row["local_after"])
        self.assertTrue(row["representation_conclusion_eligible"])
        self.assertIs(row["numerical_conclusion_eligible"], False)
        self.assertIsNone(row["query"]["gross_mm3"])
        self.assertIs(row["eligible_final_verdict"], False)
        artifact = row["raw_common_brep"]
        self.assertEqual((self.out / artifact["path"]).read_bytes(), b"invalid BREP")
        self.assertEqual(artifact["bytes"], len(b"invalid BREP"))
        self.assertEqual(artifact["sha256"], hashlib.sha256(b"invalid BREP").hexdigest())
        manifest = self.report("manifest.json")
        self.assertEqual(manifest["status"], "diagnostic-completed")
        self.assertEqual(manifest["outputs"][artifact["path"]], artifact["sha256"])

    def test_archive_or_input_gate_blocks_reconstruction_and_query(self):
        for gate in (self.verify, self.load_archive):
            with self.subTest(gate=gate):
                self.out = self.out.with_name(f"input-{gate is self.verify}")
                gate.side_effect = ValueError("frozen input receipt failed")
                self.assertNotEqual(subject.run(self.out), 0)
                self.assertEqual(self.report("manifest.json")["status"], "failed")
                self.assertIn("frozen input receipt failed", self.report("manifest.json")["error"])
                self.construct.assert_not_called()
                self.query.assert_not_called()
                gate.side_effect = None

    def test_analytic_failure_is_retained_before_any_historical_query(self):
        self.analytic.return_value = {"touching": {"valid": False}}
        self.check_analytic.side_effect = ValueError("analytical prerequisite failed")
        self.assertNotEqual(subject.run(self.out), 0)
        self.assertEqual(self.report("analytic-controls.json"), {"touching": {"valid": False}})
        self.construct.assert_not_called()
        self.query.assert_not_called()

    def test_bad_lineage_or_archived_geometry_and_root_state_blocks_relocation(self):
        for case in ("lineage", "archived_geometry", "archived_inertia", "archived_free"):
            with self.subTest(case=case):
                output = self.out.with_name(case)
                first = self.archive["before"][0]
                prior_free = first["free"]
                prior_volume = first["properties"]["volume_mm3"]
                prior_inertia = first["properties"]["central_inertia_mm5"][0][0]
                try:
                    if case == "lineage":
                        self.setup[0]["child_is_same"] = False
                    elif case == "archived_geometry":
                        first["properties"]["volume_mm3"] = 5
                    elif case == "archived_inertia":
                        first["properties"]["central_inertia_mm5"][0][0] = 5
                    else:
                        first["free"] = not prior_free
                    self.assertNotEqual(subject.run(output), 0)
                    row = json.loads((output / "pair-local.json").read_bytes())
                    self.assertIn("error", row)
                    self.assertEqual(row["setup"], self.setup)
                    self.locate.assert_not_called()
                    self.query.assert_not_called()
                finally:
                    self.setup[0]["child_is_same"] = True
                    first["free"] = prior_free
                    first["properties"]["volume_mm3"] = prior_volume
                    first["properties"]["central_inertia_mm5"][0][0] = prior_inertia

    def test_failed_inverse_or_incorrect_datum_blocks_numerical_query(self):
        for defect, value in (("exact_inverse", False), ("datum_mm", [0, 0, 0])):
            with self.subTest(defect=defect):
                output = self.out.with_name(defect)
                self.locate.side_effect = [
                    (self.local[0], placement(DELTA)),
                    (self.local[1], {**placement(DELTA), defect: value}),
                ]
                self.assertNotEqual(subject.run(output), 0)
                row = json.loads((output / "pair-local.json").read_bytes())
                self.assertTrue(any(proof[defect] == value for proof in row["placement"]))
                self.query.assert_not_called()

    def test_original_mutation_during_relocation_stops_before_query(self):
        def changed_on_locate(shape, transform, delta):
            result = self.relocate(shape, transform, delta)
            self.frees[shape] = not self.frees[shape]
            return result

        self.locate.side_effect = changed_on_locate
        self.assertNotEqual(subject.run(self.out), 0)
        row = self.report()
        self.assertNotEqual(row["original_before"], row["original_after_placement"])
        self.query.assert_not_called()

    def test_mutation_after_query_never_supports_a_representation_or_numeric_conclusion(self):
        for changed in (*self.original, *self.local):
            with self.subTest(changed=changed):
                output = self.out.with_name(changed)
                prior = self.frees[changed]

                def mutating_query(first, second, *, known_empty, retained):
                    self.observe(first, second, known_empty=known_empty, retained=retained)
                    self.frees[changed] = not prior
                    return {"gross_mm3": 2e-6, "errors": [], "raw_dimension": 3,
                            "raw_result_type": COMPOUND_TYPE,
                            "exceeds_pair_threshold": True, "operands_unchanged": [True, True],
                            "raw": {"valid": True, "fingerprint": RESULT_FINGERPRINT,
                                    "shape_counts": {"TopAbs_COMPOUND": 1, "TopAbs_SOLID": 1}}}

                try:
                    self.query.side_effect = mutating_query
                    subject.run(output)
                    row = json.loads((output / "pair-local.json").read_bytes())
                    self.assertEqual(row["query"]["gross_mm3"], 2e-6)
                    self.assertIs(row["numerical_conclusion_eligible"], False)
                    self.assertIs(row["representation_conclusion_eligible"], False)
                    self.assertEqual((output / row["raw_common_brep"]["path"]).read_bytes(), b"invalid BREP")
                finally:
                    self.frees[changed] = prior

    def test_valid_uncertified_empty_change_keeps_null_volume(self):
        def empty_query(first, second, *, known_empty, retained):
            self.observe(first, second, known_empty=known_empty, retained=retained)
            return {"gross_mm3": None, "errors": [UNCERTIFIED], "raw_dimension": -1,
                    "raw_result_type": COMPOUND_TYPE,
                    "exceeds_pair_threshold": None, "operands_unchanged": [True, True],
                    "raw": {"valid": True, "fingerprint": RESULT_FINGERPRINT,
                            "shape_counts": {"TopAbs_COMPOUND": 1}}}

        self.query.side_effect = empty_query
        self.assertEqual(subject.run(self.out), 0)
        row = self.report()
        self.assertIs(row["representation_conclusion_eligible"], True)
        self.assertIs(row["numerical_conclusion_eligible"], False)
        self.assertTrue(row["query"]["raw"]["valid"])
        self.assertIsNone(row["query"]["gross_mm3"])

    def test_missing_or_incoherent_raw_proof_never_supports_conclusions(self):
        for defect in ("missing_fingerprint", "wrong_fingerprint", "missing_result_type", "null_threshold"):
            with self.subTest(defect=defect):
                output = self.out.with_name(defect)
                raw = json.loads(json.dumps(INVALID))
                if defect == "missing_fingerprint":
                    raw["raw"].pop("fingerprint")
                elif defect == "wrong_fingerprint":
                    raw["raw"]["fingerprint"] = "0" * 64
                elif defect == "missing_result_type":
                    raw.pop("raw_result_type")
                else:
                    raw["exceeds_pair_threshold"] = True

                def incomplete_query(first, second, *, known_empty, retained):
                    self.observe(first, second, known_empty=known_empty, retained=retained)
                    return raw

                self.query.side_effect = incomplete_query
                subject.run(output)
                row = json.loads((output / "pair-local.json").read_bytes())
                self.assertEqual(row["query"], raw)
                self.assertIs(row["representation_conclusion_eligible"], False)
                self.assertIs(row["numerical_conclusion_eligible"], False)
                self.assertEqual((output / row["raw_common_brep"]["path"]).read_bytes(), b"invalid BREP")

    def test_existing_output_directory_is_never_overwritten(self):
        self.out.mkdir()
        sentinel = self.out / "manifest.json"
        sentinel.write_text("earlier attempt")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.assertEqual(sentinel.read_text(), "earlier attempt")
        self.verify.assert_not_called()
        self.query.assert_not_called()
