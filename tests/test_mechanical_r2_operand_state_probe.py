"""Pure orchestration regressions for the planned 060 operand-state probe."""
from contextlib import ExitStack
from datetime import datetime
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from experiments import mechanical_r2_operand_state_probe as subject


BOUNDARIES = (
    "serialization-only",
    "inspection-only",
    "solids-lookup",
    "raw-common-build",
    "result-inspect",
    "result-measure",
    "operand-postinspect",
    "geometry-change",
)


def read_json(path):
    return json.loads(path.read_text())


class Operand:
    def __init__(self, pair, side):
        self.pair = pair
        self.side = side
        self.wrapped = self
        self.geometry = side
        self.flags = 0
        self.payload = f"immutable {side}".encode()
        self.lookups = 0

    def solids(self):
        self.lookups += 1
        return [self]


class CommonResult:
    def __init__(self):
        self.wrapped = self
        self.payload = b"empty Common"
        self.flags = 0
        self.lookups = 0

    def ShapeType(self):
        return "TopAbs_COMPOUND"

    def solids(self):
        self.lookups += 1
        return []

    @property
    def volume(self):
        raise AssertionError("Empty Common has no solid volume to read")


class OperandStateProbeTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(TemporaryDirectory())
        self.out = Path(scratch) / "060"
        self.pairs = []
        self.common_results = {}
        self.common = Mock(side_effect=self.build_common)
        self.serialize = Mock(side_effect=lambda operand: operand.payload)
        self.inspect = Mock(side_effect=self.inspect_shape)
        self.flags = Mock(side_effect=lambda operand: [(operand.flags,)])
        self.move = Mock(side_effect=self.move_operand)
        self.runtime = Mock()
        self.stack = self.enterContext(ExitStack())
        for name, fixture in (
                ("fresh_pair", self.fresh_pair), ("serialize_operand", self.serialize),
                ("operand_flags", self.flags), ("inspect_operand", self.inspect),
                ("raw_common", self.common), ("move_operand", self.move)):
            self.stack.enter_context(patch.object(subject, name, fixture))
        self.stack.enter_context(patch.object(subject.controls, "verify_runtime", self.runtime))

    def fresh_pair(self):
        pair = tuple(Operand(len(self.pairs), side) for side in ("left", "right"))
        self.pairs.append(pair)
        return pair

    def move_operand(self, original):
        moved = Operand(original.pair, original.side)
        moved.geometry = "translated"
        moved.payload = b"translated geometry"
        return moved

    def build_common(self, first, second):
        self.assertEqual(first.pair, second.pair)
        result = self.common_results[first.pair] = CommonResult()
        return result

    def inspect_shape(self, shape):
        if isinstance(shape, CommonResult):
            return {"valid": True, "shape_counts": {"TopAbs_COMPOUND": 1}}
        return {"valid": True, "position": shape.geometry}

    def boundary(self, name):
        return read_json(self.out / f"{name}.json")

    def read_payload(self, record):
        data = (self.out / record["path"]).read_bytes()
        self.assertEqual(record["bytes"], len(data))
        self.assertEqual(record["sha256"], hashlib.sha256(data).hexdigest())
        return data

    def test_fresh_operand_pairs_and_exact_bytes_for_all_boundaries(self):
        self.assertEqual(subject.run(self.out), 0)
        self.runtime.assert_called_once()
        self.assertEqual(len(self.pairs), len(BOUNDARIES))
        self.assertEqual([call.args[0].pair for call in self.common.call_args_list], [3, 4, 5, 6])
        for index, name in enumerate(BOUNDARIES):
            with self.subTest(boundary=name):
                row = self.boundary(name)
                start = datetime.fromisoformat(row["started_at"])
                finish = datetime.fromisoformat(row["finished_at"])
                self.assertIsNotNone(start.utcoffset())
                self.assertLessEqual(start, finish)
                self.assertEqual(row["boundary"], name)
                self.assertIs(row["eligible_final_verdict"], False)
                before, after = row["baseline"], row["endpoint"]
                self.assertEqual(len(before), 2)
                self.assertEqual(len(after), 2)
                for record, side in zip(before, ("left", "right"), strict=True):
                    self.assertEqual(self.read_payload(record["serialization"]), f"immutable {side}".encode())
                    self.assertEqual(record["flags_before_serialization"], [[0]])
                    self.assertEqual(record["flags_after_serialization"], [[0]])
                    self.assertEqual(record["inspection"], {"valid": True, "position": side})
                for record in after:
                    self.read_payload(record["serialization"])
                if name in ("raw-common-build", "result-inspect", "result-measure", "operand-postinspect"):
                    self.assertEqual(self.read_payload(row["raw_common"]), b"empty Common")
                else:
                    self.assertIsNone(row.get("raw_common"))
                if name in ("result-measure", "operand-postinspect"):
                    self.assertEqual(row["result_measurement"], {
                        "raw_dimension": -1, "raw_result_type": "TopAbs_COMPOUND",
                        "solid_count": 0, "volume_mm3": 0,
                    })
                    self.assertGreater(self.common_results[index].lookups, 0)
                else:
                    self.assertIsNone(row.get("result_measurement"))
                expected = int(name in ("solids-lookup", "raw-common-build",
                                        "result-inspect", "result-measure", "operand-postinspect"))
                self.assertEqual([item.lookups for item in self.pairs[index]], [expected] * 2)
        self.assertEqual(self.boundary("geometry-change")["classification"], "changed")
        self.assertEqual(self.boundary("geometry-change")["operands_unchanged"], [True, False])
        status = read_json(self.out / "manifest.json")
        self.assertEqual(status["status"], "diagnostic-completed")
        self.assertEqual(status["unit_order"], list(BOUNDARIES))
        self.assertIs(status["eligible_final_verdict"], False)
        self.assertIsNone(status["first_differing_boundary"])
        for name in BOUNDARIES:
            relative = f"{name}.json"
            self.assertEqual(status["outputs"][relative],
                             hashlib.sha256((self.out / relative).read_bytes()).hexdigest())

    def test_raw_build_change_is_detected_and_never_accepted(self):
        def change_at_build(first, second):
            result = self.build_common(first, second)
            second.payload = b"changed during Common"
            second.flags = 1
            return result

        self.common.side_effect = change_at_build
        self.assertEqual(subject.run(self.out), 0)
        manifest = read_json(self.out / "manifest.json")
        self.assertEqual(manifest["first_differing_boundary"], "raw-common-build")
        self.assertIs(manifest["eligible_final_verdict"], False)
        row = self.boundary("raw-common-build")
        self.assertEqual(row["classification"], "changed")
        self.assertEqual(row["operands_unchanged"], [True, False])
        self.assertEqual(self.read_payload(row["baseline"][1]["serialization"]), b"immutable right")
        self.assertEqual(self.read_payload(row["endpoint"][1]["serialization"]), b"changed during Common")
        self.assertEqual(row["endpoint"][1]["flags_before_serialization"], [[1]])
        self.assertEqual(self.read_payload(row["raw_common"]), b"empty Common")

    def test_serialization_observer_change_prevents_downstream_attribution(self):
        def observing_serializer(operand):
            payload = operand.payload
            if isinstance(operand, Operand):
                operand.flags += 1
                operand.payload = b"changed by serialization"
            return payload

        self.serialize.side_effect = observing_serializer
        self.assertEqual(subject.run(self.out), 0)
        row = self.boundary("serialization-only")
        self.assertEqual(row["classification"], "observer-sensitive")
        self.assertEqual(self.read_payload(row["baseline"][1]["serialization"]), b"immutable right")
        self.assertEqual(self.read_payload(row["endpoint"][1]["serialization"]), b"changed by serialization")
        self.assertEqual(row["baseline"][1]["flags_before_serialization"], [[0]])
        self.assertEqual(row["baseline"][1]["flags_after_serialization"], [[1]])
        failed_attribution = read_json(self.out / "manifest.json")
        self.assertIs(failed_attribution["observer_sensitive"], True)
        self.assertIsNone(failed_attribution["first_differing_boundary"])
        self.assertIs(failed_attribution["eligible_final_verdict"], False)

    def test_inspection_observer_change_prevents_query_attribution(self):
        def observing_inspection(operand):
            if isinstance(operand, Operand) and operand.pair == 1:
                operand.flags += 1
                operand.payload = b"changed by inspection"
            return self.inspect_shape(operand)

        self.inspect.side_effect = observing_inspection
        self.assertEqual(subject.run(self.out), 0)
        row = self.boundary("inspection-only")
        self.assertEqual(row["classification"], "observer-sensitive")
        self.assertEqual(self.read_payload(row["baseline"][1]["serialization"]), b"immutable right")
        self.assertEqual(self.read_payload(row["endpoint"][1]["serialization"]), b"changed by inspection")
        status = read_json(self.out / "manifest.json")
        self.assertIs(status["observer_sensitive"], True)
        self.assertIsNone(status["first_differing_boundary"])
        self.assertIs(status["eligible_final_verdict"], False)

    def test_observer_failure_retains_available_exact_evidence_and_terminal_manifest(self):
        right_inspections = []

        def failing_inspection(operand):
            if operand.pair == 0 and operand.side == "right":
                right_inspections.append(operand)
                if len(right_inspections) == 2:
                    self.assertIs(right_inspections[0], operand)
                    raise RuntimeError("synthetic observer failure")
            return {"valid": True, "position": operand.geometry}

        self.inspect.side_effect = failing_inspection
        self.assertNotEqual(subject.run(self.out), 0)
        row = self.boundary("serialization-only")
        self.assertEqual(row["classification"], "error")
        self.assertIn("synthetic observer failure", row["error"])
        self.assertEqual(self.read_payload(row["baseline"][1]["serialization"]), b"immutable right")
        self.assertEqual(self.read_payload(row["endpoint"][1]["serialization"]), b"immutable right")
        manifest = read_json(self.out / "manifest.json")
        self.assertEqual(manifest["status"], "failed")
        self.assertIs(manifest["eligible_final_verdict"], False)
        self.common.assert_not_called()

    def test_existing_directory_is_rejected_before_runtime_or_observation(self):
        self.out.mkdir()
        old = self.out / "manifest.json"
        old.write_text("preserved earlier attempt")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.assertEqual(old.read_text(), "preserved earlier attempt")
        self.runtime.assert_not_called()
        self.serialize.assert_not_called()
