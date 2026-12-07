"""Localize operand-state changes on bounded analytic OCCT fixtures."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import platform
import sys

from experiments import mechanical_r2_boolean as boolean
from experiments import mechanical_r2_interface_probe as probe
from experiments import mechanical_r2_probe_controls as controls
from experiments import mechanical_r2_routing_support as support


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
SOURCE_PATHS = (
    *controls.SOURCE_PATHS,
    "experiments/mechanical_r2_operand_state_probe.py",
    "experiments/mechanical_r2_boolean.py",
    "experiments/mechanical_r2_routing_support.py",
)
DIMENSIONS = {"TopAbs_VERTEX": 0, "TopAbs_EDGE": 1, "TopAbs_FACE": 2, "TopAbs_SOLID": 3}


def fresh_pair():
    import build123d as b

    return b.Box(1, .1, .1), b.Box(1, .1, .1).translate((1.01, 0, 0))


def serialize_operand(shape):
    from build123d.persistence import serialize_shape

    return serialize_shape(shape.wrapped)


def operand_flags(shape):
    return list(support.band_flags(shape.wrapped))


def inspect_operand(shape):
    return probe.inspect_shape(shape)


def raw_common(first, second):
    import build123d as b

    return b.Compound.cast(boolean.raw("common", first, second))


def move_operand(shape):
    return shape.translate((0, 1, 0))


def retain_bytes(out, manifest, name, payload):
    if not payload:
        raise ValueError(f"Empty serialization: {name}")
    with (out / name).open("xb") as file:
        file.write(payload)
    digest = probe.digest(payload)
    manifest["outputs"][name] = digest
    return {"path": name, "bytes": len(payload), "sha256": digest}


def snapshot(out, manifest, row, moment, pair):
    for side, operand in zip(("left", "right"), pair, strict=True):
        sample = {"side": side, "started_at": controls.timestamp()}
        row[moment].append(sample)
        try:
            sample["flags_before_serialization"] = operand_flags(operand)
            name = f"{row['boundary']}-{moment}-{side}.brep"
            sample["serialization"] = retain_bytes(out, manifest, name, serialize_operand(operand))
            sample["flags_after_serialization"] = operand_flags(operand)
            sample["inspection"] = inspect_operand(operand)
            sample["flags_after_inspection"] = operand_flags(operand)
        finally:
            sample["finished_at"] = controls.timestamp()


def measure_result(result, inspection):
    if inspection["valid"] is not True:
        raise ValueError("Invalid raw OCCT Common")
    dimension = max((DIMENSIONS.get(kind, -1) for kind in inspection["shape_counts"]), default=-1)
    solids = result.solids()
    return {"raw_dimension": dimension, "raw_result_type": str(result.wrapped.ShapeType()),
            "solid_count": len(solids), "volume_mm3": float(result.volume) if solids else 0}


@contextmanager
def timed_operation(row, name):
    receipt = {"name": name, "started_at": controls.timestamp()}
    row["operations"].append(receipt)
    try:
        yield
    finally:
        receipt["finished_at"] = controls.timestamp()


def run_unit(out, manifest, boundary, index):
    row = {"boundary": boundary, "started_at": controls.timestamp(),
           "eligible_final_verdict": False, "baseline": [], "endpoint": [],
           "operations": []}
    result = None
    try:
        pair = fresh_pair()
        snapshot(out, manifest, row, "baseline", pair)
        if boundary == "geometry-change":
            with timed_operation(row, "translate-right"):
                pair = pair[0], move_operand(pair[1])
        else:
            if index >= 1:
                with timed_operation(row, "inspect-operands"):
                    for operand in pair:
                        inspect_operand(operand)
            if index != 1:
                with timed_operation(row, "serialize-operands"):
                    for operand in pair:
                        serialize_operand(operand)
            if index >= 2:
                with timed_operation(row, "lookup-operand-solids"):
                    for operand in pair:
                        operand.solids()
            if index >= 3:
                with timed_operation(row, "build-raw-common"):
                    result = raw_common(*pair)
            if index >= 4:
                with timed_operation(row, "inspect-result"):
                    row["result_inspection"] = inspect_operand(result)
            if index >= 5:
                with timed_operation(row, "measure-result"):
                    row["result_measurement"] = measure_result(result, row["result_inspection"])
            if index >= 6:
                with timed_operation(row, "serialize-and-postinspect-operands"):
                    for operand in pair:
                        serialize_operand(operand)
                    for operand in pair:
                        inspect_operand(operand)
        snapshot(out, manifest, row, "endpoint", pair)

        unchanged = row["operands_unchanged"] = []
        for before, after in zip(row["baseline"], row["endpoint"], strict=True):
            unchanged.append(
                before["serialization"]["sha256"] == after["serialization"]["sha256"]
                and before["flags_before_serialization"] == after["flags_before_serialization"]
                and before["flags_after_serialization"] == after["flags_after_serialization"]
                and before["inspection"] == after["inspection"]
                and before["flags_after_inspection"] == after["flags_after_inspection"])
        observer_changed = any(
            sample["flags_before_serialization"] != sample["flags_after_serialization"]
            or sample["flags_after_serialization"] != sample["flags_after_inspection"]
            for sample in row["baseline"] + row["endpoint"])
        if observer_changed or (index <= 1 and not all(unchanged)):
            manifest["observer_sensitive"] = True
            row["classification"] = "observer-sensitive"
        else:
            row["classification"] = "unchanged" if all(unchanged) else "changed"
    except Exception as exc:
        row.update(classification="error", error=probe.error(exc))

    # Capture the raw result after sampling the operands to avoid inserting
    # an extra serialization observer before the endpoint measurement.
    if result is not None:
        try:
            row["raw_common"] = retain_bytes(
                out, manifest, f"{boundary}-common.brep", serialize_operand(result))
        except Exception as exc:
            row["raw_common_error"] = probe.error(exc)
            row.setdefault("error", row["raw_common_error"])
            row["classification"] = "error"
    row["finished_at"] = controls.timestamp()
    name = f"{boundary}.json"
    controls.write_json(out / name, row)
    manifest["outputs"][name] = probe.digest((out / name).read_bytes())
    if row["classification"] == "error":
        raise RuntimeError(f"{boundary}: {row['error']}")
    return row


def run(out):
    out.mkdir(exist_ok=False)
    executing = {"packages": {}}
    manifest = {
        "schema_version": 1,
        "scope": "Analytic disjoint-operand state diagnostic",
        "status": "failed",
        "eligible_final_verdict": False,
        "started_at": controls.timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "executing": executing,
        "inputs": {},
        "outputs": {},
        "unit_order": [],
        "observer_sensitive": False,
        "first_differing_boundary": None,
        "limitation": "One process executes the recorded unit order. Process-global first-call effects remain possible.",
        "next_step": "Review exact state differences before proposing any change to the Common checks.",
    }
    try:
        executing.update(
            python=platform.python_version(),
            platform=platform.platform(),
            executable=sys.executable,
            thread_env={name: os.environ.get(name) for name in controls.THREAD_VARS},
        )
        lock = (probe.ROOT / controls.LOCK_PATH).read_bytes()
        for path in SOURCE_PATHS:
            data = lock if path == controls.LOCK_PATH else (probe.ROOT / path).read_bytes()
            manifest["inputs"][path] = probe.digest(data)
        controls.verify_runtime(executing, lock)

        first_difference = None
        for index, boundary in enumerate(BOUNDARIES):
            manifest["unit_order"].append(boundary)
            row = run_unit(out, manifest, boundary, index)
            if boundary == "geometry-change":
                before, after = (row[moment][1]["inspection"] for moment in ("baseline", "endpoint"))
                semantic_before = {key: value for key, value in before.items() if key != "fingerprint"}
                semantic_after = {key: value for key, value in after.items() if key != "fingerprint"}
                left_unchanged, right_unchanged = row["operands_unchanged"]
                if (right_unchanged or semantic_before == semantic_after
                        or (not manifest["observer_sensitive"] and not left_unchanged)):
                    raise RuntimeError("The deliberate right-operand translation was not detected")
            elif row["classification"] == "changed" and first_difference is None:
                first_difference = boundary
        if not manifest["observer_sensitive"]:
            manifest["first_differing_boundary"] = first_difference
        manifest["status"] = "diagnostic-completed"
        return 0
    except Exception as exc:
        manifest["error"] = probe.error(exc)
        return 1
    finally:
        manifest["finished_at"] = controls.timestamp()
        controls.write_json(out / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh caller-owned directory with an existing parent")
    return run(parser.parse_args().output)


if __name__ == "__main__":
    raise SystemExit(main())
