"""Compare fresh direct and parent-contained operands on analytic controls."""
import argparse
import math
import os
from pathlib import Path
import platform
import sys

from experiments import mechanical_r2_boolean as boolean
from experiments import mechanical_r2_interface_probe as probe
from experiments import mechanical_r2_operand_state_probe as state_probe
from experiments import mechanical_r2_probe_controls as controls
from experiments import mechanical_r2_routing_support as support
from experiments.mechanical_r2_operand_state_probe import serialize_operand


CASES = {
    "disjoint": (-.01, 0),
    "touching": (0, 0),
    "positive_below_pair_gate": (.00005, 5e-7),
    "positive_above_pair_gate": (.0002, 2e-6),
}
SOURCE_PATHS = (*state_probe.SOURCE_PATHS, "experiments/mechanical_r2_owned_controls.py")
COMPOUND = "TopAbs_COMPOUND"


class PairSetup(list):
    """Keep actual OCCT parents alive alongside serializable setup evidence."""

    def __init__(self):
        super().__init__()
        self.parents = []


def geometry_properties(shape):
    # The existing numerical checker uses this same frozen property implementation.
    from experiments.mechanical_r2_system_cad import properties

    return properties(shape)


def fresh_pair(context, penetration):
    import build123d as b
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound, TopoDS_Iterator

    pair = b.Box(1, .1, .1), b.Box(1, .1, .1).translate((1 - penetration, 0, 0))
    setup = PairSetup()
    for operand in pair:
        wrapped = operand.wrapped
        receipt = {
            "root_type": wrapped.ShapeType().name,
            "free_before_parent": wrapped.Free(),
            "geometry_before": geometry_properties(operand),
            "placement_before": probe.occurrence_state(wrapped),
            "parent_retained": False,
            "child_is_same": False,
        }
        setup.append(receipt)
        if context == "owned":
            parent = TopoDS_Compound()
            builder = BRep_Builder()
            try:
                builder.MakeCompound(parent)
                builder.Add(parent, wrapped)
                setup.parents.append(parent)
                receipt["parent_retained"] = not parent.IsNull()
                children = TopoDS_Iterator(parent)
                if children.More():
                    receipt["child_is_same"] = bool(children.Value().IsSame(wrapped))
                    children.Next()
                    receipt["child_is_same"] &= not children.More()
            except Exception as exc:
                receipt["error"] = probe.error(exc)
        receipt.update(free=wrapped.Free(), geometry_after=geometry_properties(operand),
                       placement_after=probe.occurrence_state(wrapped))
    return pair, setup


def check_setup(context, setup):
    if len(setup) != 2:
        raise ValueError("Incomplete operand setup")
    owned = context == "owned"
    for row in setup:
        if "error" in row:
            raise ValueError(f"Parent setup failed: {row['error']}")
        if (row["root_type"] != COMPOUND or row["free_before_parent"] is not True
                or row["free"] is not (not owned)
                or row["parent_retained"] is not owned or row["child_is_same"] is not owned
                or row["geometry_before"] != row["geometry_after"]
                or row.get("placement_before") != row.get("placement_after")):
            raise ValueError("Operand containment, compound identity or geometry check failed")


def operand_state(shape):
    wrapped = shape.wrapped
    free = wrapped.Free()
    flags = list(support.band_flags(wrapped))
    flags[0] = (free, *flags[0])
    return {"root_type": wrapped.ShapeType().name, "free": free, "flags": flags,
            "properties": geometry_properties(shape), "placement": probe.occurrence_state(wrapped)}


def raw_build(first, second):
    return boolean.raw("common", first, second)


def cast_common(raw):
    import build123d as b

    return b.Compound.cast(raw)


def move_operand(shape):
    return shape.translate((0, 1, 0))


def snapshot(out, manifest, prefix, pair, samples):
    for side, shape in zip(("left", "right"), pair, strict=True):
        sample = {"side": side, "started_at": controls.timestamp()}
        samples.append(sample)
        try:
            sample["serialization"] = state_probe.retain_bytes(
                out, manifest, f"{prefix}-{side}.brep", serialize_operand(shape))
            sample.update(operand_state(shape))
        finally:
            sample["finished_at"] = controls.timestamp()


def unchanged(before, after):
    return (
        before["serialization"]["sha256"] == after["serialization"]["sha256"]
        and all(before.get(key) == after.get(key)
                for key in ("root_type", "free", "flags", "properties", "placement"))
    )


def trace_case(out, manifest, name, row, pair):
    trace = row["trace"] = {}
    timings = row["trace_timings"] = {}
    snapshot(out, manifest, f"{name}-before", pair, trace.setdefault("before", []))
    timings["build_started_at"] = controls.timestamp()
    raw = raw_build(*pair)
    timings["build_finished_at"] = controls.timestamp()
    snapshot(out, manifest, f"{name}-post-build", pair, trace.setdefault("post_build", []))
    timings["cast_started_at"] = controls.timestamp()
    cast = cast_common(raw)
    timings["cast_finished_at"] = controls.timestamp()
    snapshot(out, manifest, f"{name}-post-cast", pair, trace.setdefault("post_cast", []))
    return cast


def check_trace(trace, direct_disjoint):
    before = trace["before"]
    if direct_disjoint:
        for first, built, cast in zip(before, trace["post_build"], trace["post_cast"], strict=True):
            if (first["free"] is not True or cast["free"] is not False
                    or first["serialization"]["sha256"] == cast["serialization"]["sha256"]):
                raise ValueError("Expected direct disjoint compound root Free change was not observed")
            for state in (built, cast):
                if (state["root_type"] != first["root_type"]
                        or state["properties"] != first["properties"]
                        or state.get("placement") != first.get("placement")
                        or state["flags"][0][1:] != first["flags"][0][1:]
                        or state["flags"][1:] != first["flags"][1:]):
                    raise ValueError("Unexpected direct disjoint geometry or non-root-Free flag change")
        return
    for end in (trace["post_build"], trace["post_cast"]):
        if not all(unchanged(first, last) for first, last in zip(before, end, strict=True)):
            raise ValueError("Trace operands changed during raw Build or result cast")


def check_verdict(report, name, expected, direct_disjoint):
    flags = report.get("operands_unchanged", [])
    volume = report.get("gross_mm3")
    if direct_disjoint:
        if (volume is not None or report.get("exceeds_pair_threshold") is not None
                or len(flags) != 2 or any(flag is not False for flag in flags)
                or report.get("errors") != ["Operand state changed or could not be verified"]):
            raise ValueError("Direct disjoint query did not retain the expected immutability failure")
        return
    if (type(volume) not in (int, float) or not math.isfinite(volume) or volume < 0
            or not math.isclose(volume, expected, rel_tol=0, abs_tol=controls.VOLUME_TOL_MM3)
            or report.get("errors") != [] or len(flags) != 2
            or any(flag is not True for flag in flags)
            or report.get("exceeds_pair_threshold") is not (expected > probe.PAIR_TOL)):
        raise ValueError(f"Existing checker rejected {name} or disagreed with its analytic volume")


def write_report(out, manifest, name, row):
    row["finished_at"] = controls.timestamp()
    path = out / f"{name}.json"
    controls.write_json(path, row)
    manifest["outputs"][path.name] = probe.digest(path.read_bytes())


def run_case(out, manifest, context, name, penetration, expected):
    unit = f"{context}-{name}"
    row = {"context": context, "case": name, "expected_mm3": expected,
           "started_at": controls.timestamp(), "eligible_final_verdict": False}
    try:
        pair, setup = fresh_pair(context, penetration)
        row["trace_setup"] = setup
        check_setup(context, setup)
        trace_case(out, manifest, unit, row, pair)

        pair, setup = fresh_pair(context, penetration)
        row["query_setup"] = setup
        check_setup(context, setup)
        row["query_started_at"] = controls.timestamp()
        try:
            row["query"] = probe.observe_common(*pair, known_empty=expected == 0)
        finally:
            row["query_finished_at"] = controls.timestamp()
        direct_disjoint = context == "direct" and name == "disjoint"
        check_trace(row["trace"], direct_disjoint)
        check_verdict(row["query"], unit, expected, direct_disjoint)
    except Exception as exc:
        row["error"] = probe.error(exc)
    finally:
        write_report(out, manifest, unit, row)
    return "error" not in row


def run_detector(out, manifest):
    name = "geometry-change"
    row = {"started_at": controls.timestamp(), "eligible_final_verdict": False,
           "before": [], "after": []}
    try:
        pair, setup = fresh_pair("owned", CASES["disjoint"][0])
        row["setup"] = setup
        check_setup("owned", setup)
        snapshot(out, manifest, f"{name}-before", pair, row["before"])
        moved = pair[0], move_operand(pair[1])
        snapshot(out, manifest, f"{name}-after", moved, row["after"])
        row["operands_unchanged"] = [
            unchanged(first, last) for first, last in zip(row["before"], row["after"], strict=True)]
        if (row["operands_unchanged"] != [True, False]
                or row["before"][1]["properties"] == row["after"][1]["properties"]):
            raise ValueError("Deliberate right-operand geometry change was not isolated and detected")
    except Exception as exc:
        row["error"] = probe.error(exc)
    finally:
        write_report(out, manifest, name, row)
    return "error" not in row


def run(out):
    out.mkdir(exist_ok=False)
    executing = {"packages": {}}
    manifest = {
        "schema_version": 1, "scope": "Bounded analytic direct and contained compound controls",
        "status": "failed", "eligible_final_verdict": False, "started_at": controls.timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
        "executing": executing, "inputs": {}, "outputs": {}, "unit_order": [], "failed_units": [],
        "pair_threshold_mm3": probe.PAIR_TOL, "witness_threshold_mm3": probe.WITNESS_TOL,
        "volume_absolute_tolerance_mm3": controls.VOLUME_TOL_MM3,
        "limitation": "Single process, so global call-order effects remain possible.",
        "next_step": "Review the analytic context before separately authorizing any historical pair work.",
    }
    try:
        executing.update(python=platform.python_version(), platform=platform.platform(),
                         executable=sys.executable,
                         thread_env={name: os.environ.get(name) for name in controls.THREAD_VARS})
        lock = (probe.ROOT / controls.LOCK_PATH).read_bytes()
        for path in SOURCE_PATHS:
            data = lock if path == controls.LOCK_PATH else (probe.ROOT / path).read_bytes()
            manifest["inputs"][path] = probe.digest(data)
        controls.verify_runtime(executing, lock)

        for context in ("direct", "owned"):
            for name, (penetration, expected) in CASES.items():
                unit = f"{context}-{name}"
                manifest["unit_order"].append(unit)
                if not run_case(out, manifest, context, name, penetration, expected):
                    manifest["failed_units"].append(unit)
        manifest["unit_order"].append("geometry-change")
        if not run_detector(out, manifest):
            manifest["failed_units"].append("geometry-change")
        if manifest["failed_units"]:
            raise ValueError("One or more analytic context controls failed")
        manifest["status"] = "controls-passed"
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
