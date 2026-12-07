"""Run two bounded source-native jacket diagnostics with frozen 056 inputs."""
import argparse
import math
import os
from pathlib import Path
import platform
import sys

from experiments import mechanical_r2_interface_probe as probe
from experiments import mechanical_r2_operand_state_probe as state_probe
from experiments import mechanical_r2_owned_controls as owned
from experiments import mechanical_r2_probe_controls as controls
from experiments import mechanical_r2_routing as routing
from experiments import mechanical_r2_routing_support as support


CONTROL = (("harness/cut-023", 6), ("tack/cut-023-2", 0))
PERSISTENT = (("harness/cut-118", 3), ("tack/cut-118-2", 0))
UNCERTIFIED = "Unbounded volume or empty result without certified separation/contact"
SOURCE_PATHS = (*owned.SOURCE_PATHS, "experiments/mechanical_r2_source_probe.py")
COMPOUND_TYPE = "TopAbs_ShapeEnum.TopAbs_COMPOUND"


class VerifiedDesign(dict):
    """Carry the packet's recorded owner properties with the verified descriptor."""

    def __init__(self, design, properties):
        super().__init__(design)
        self.packet_properties = properties


def verify_inputs(manifest):
    executing = manifest["executing"]
    executing.update(python=platform.python_version(), platform=platform.platform(),
                     executable=sys.executable,
                     thread_env={name: os.environ.get(name) for name in controls.THREAD_VARS})
    lock = (probe.ROOT / controls.LOCK_PATH).read_bytes()
    for path in SOURCE_PATHS:
        data = lock if path == controls.LOCK_PATH else (probe.ROOT / path).read_bytes()
        manifest["inputs"][path] = probe.digest(data)
    controls.verify_runtime(executing, lock)
    if any(value != "1" for value in executing["thread_env"].values()):
        raise ValueError("Expected the frozen one-thread native runtime settings")

    inputs = probe.Inputs("git")
    inputs.env["GIT_NO_REPLACE_OBJECTS"] = "1"
    manifest["frozen_input_hashes"] = inputs.hashes
    design, report, runtime, properties = inputs.verify()
    executing["git"] = inputs.command("--version").decode().strip()
    recorded = dict(executing["packages"], python=executing["python"])
    if any(recorded.get(package) != version for package, version in runtime["tools"].items()):
        raise ValueError("Executing CAD runtime differs from the frozen producer pins")
    # Verify compressed payload identity only. The native probe never opens STEP.
    for path in ("assembly.step.gz", "units/roof.step.gz"):
        inputs.packet(path)
    if len(inputs.hashes) != 30:
        raise ValueError("Expected all 30 frozen input hashes")
    return VerifiedDesign(design, properties), report["pairs"]


def run_analytic_controls():
    reports = {}
    for name, (penetration, volume) in owned.CASES.items():
        def observe():
            pair, setup = owned.fresh_pair("owned", penetration)
            owned.check_setup("owned", setup)
            query = probe.observe_common(*pair, known_empty=volume == 0)
            return {**query, "setup": setup}

        reports[name] = probe.attempt(observe)
    return reports


def check_analytic_controls(reports):
    if reports.keys() != owned.CASES.keys():
        raise ValueError("Expected all four analytic prerequisites")
    for name, (_, expected) in owned.CASES.items():
        if reports[name].get("raw", {}).get("valid") is not True:
            raise ValueError(f"Invalid analytic prerequisite: {name}")
        owned.check_verdict(reports[name], name, expected, direct_disjoint=False)


def construct_source_pair(design, first, second):
    parent, wire, seat = probe.seat_for(design, first, second)
    if first[0] != wire["id"]:
        raise ValueError("Only the two frozen own-jacket interfaces are eligible")
    jacket = routing.tube(wire)
    tack, placement = support.placed_tack(wire, seat["at"], parent["xyz"])
    setup = owned.PairSetup()
    setup.parents.extend((jacket, tack))
    operands = []
    for key, owner, expected_count in ((first, jacket, len(wire["path"])), (second, tack, 1)):
        solids = owner.solids()
        owner_properties = owned.geometry_properties(owner)
        frozen_properties = design.packet_properties[key[0]]
        owner_matches = probe.strict_edge(owner_properties, frozen_properties)
        placed = (owner_matches if key == first else (
            placement.get("datum_mm") == parent["xyz"]
            and all(placement.get(flag) is True for flag in (
                "pass", "valid", "requested_translation", "shared_topology",
                "exact_inverse", "input_unchanged"))))
        receipt = {
            "key": list(key), "count": len(solids), "expected_count": expected_count,
            "owner_retained": not owner.wrapped.IsNull(), "owner_label": key[0],
            "owner_state": probe.occurrence_state(owner.wrapped), "owner_free": owner.wrapped.Free(),
            "owner_matches_frozen": owner_matches, "owner_properties": owner_properties,
            "frozen_owner_properties": frozen_properties, "placement_verified": placed,
            "placement_basis": "frozen installed wire paths" if key == first else "verified tack datum",
            "descriptor_parent": parent["id"], "datum_mm": parent["xyz"], "seat": seat,
            "child_is_same": False,
        }
        if key == second:
            receipt["tack_placement"] = placement
        selected = None
        if 0 <= key[1] < len(solids):
            selected = solids[key[1]]
            wrapped = selected.wrapped
            paths = [list(path) for path, child in probe.native_occurrences(owner.wrapped)
                     if child.IsSame(wrapped)]
            receipt.update(root_type=wrapped.ShapeType().name, free=wrapped.Free(),
                           occurrence_paths=paths, child_is_same=len(paths) == 1,
                           selected_state=probe.occurrence_state(wrapped))
        setup.append(receipt)
        operands.append(selected)
    return tuple(operands), setup


def check_setup(setup, keys):
    if len(setup) != len(keys):
        raise ValueError("Incomplete source occurrence setup")
    for row, key in zip(setup, keys, strict=True):
        count = row["count"]
        if (row["key"] != list(key) or not 0 <= key[1] < count
                or count != row.get("expected_count", count) or row["root_type"] != "TopAbs_SOLID"
                or any(row.get(flag) is not True for flag in (
                    "owner_retained", "child_is_same", "owner_matches_frozen", "placement_verified"))):
            raise ValueError(f"Unverified frozen source occurrence: {key}")


def operand_state(shape):
    wrapped = shape.wrapped
    free = wrapped.Free()
    flags = list(support.band_flags(wrapped))
    flags[0] = (free, *flags[0])
    payload = state_probe.serialize_operand(shape)
    if not payload:
        raise ValueError("Empty source operand serialization")
    return {"sha256": probe.digest(payload),
            "root_type": wrapped.ShapeType().name, "free": free, "flags": flags,
            "properties": owned.geometry_properties(shape),
            "placement": probe.occurrence_state(wrapped)}


def checker_unchanged(query):
    flags = query.get("operands_unchanged", [])
    return len(flags) == 2 and all(flag is True for flag in flags)


def raw_control_compatible(query, stable):
    raw = query.get("raw", {})
    dimension = query.get("raw_dimension")
    counts = raw.get("shape_counts", {})
    actual_dimension = max((state_probe.DIMENSIONS.get(kind, -1) for kind in counts), default=-1)
    if (not stable or raw.get("valid") is not True or dimension != actual_dimension
            or query.get("raw_result_type") != COMPOUND_TYPE):
        return False
    if dimension == -1:
        return (counts == {"TopAbs_COMPOUND": 1} and query.get("gross_mm3") is None
                and query.get("exceeds_pair_threshold") is None and query.get("errors") == [UNCERTIFIED])
    return (dimension in (0, 1, 2) and query.get("gross_mm3") == 0
            and query.get("exceeds_pair_threshold") is False and query.get("errors") == [])


def numerical_eligible(query, stable):
    volume = query.get("gross_mm3")
    return (stable and query.get("raw", {}).get("valid") is True and query.get("errors") == []
            and type(volume) in (int, float) and math.isfinite(volume) and volume >= 0
            and query.get("exceeds_pair_threshold") is (volume > probe.PAIR_TOL))


def save_report(out, manifest, name, report):
    path = out / f"{name}.json"
    controls.write_json(path, report)
    manifest["outputs"][path.name] = probe.digest(path.read_bytes())


def query_pair(out, manifest, design, history, keys, name, reference):
    row = {"started_at": controls.timestamp(), "status": "failed", "eligible_final_verdict": False,
           "numerical_conclusion_eligible": False}
    try:
        recorded = row["recorded_native"] = probe.recorded_pair(history, *keys)
        if reference:
            if recorded.get("gross_mm3") != 0 or "error" in recorded:
                raise ValueError("Frozen native control no longer identifies the recorded successful zero")
        elif recorded.get("error") != "Invalid OCCT common result":
            raise ValueError("Frozen persistent native failure no longer matches its recorded identity")
        pair, setup = construct_source_pair(design, *keys)
        row["setup"] = setup
        check_setup(setup, keys)

        by_key = dict(zip(keys, pair, strict=True))
        order = row["source_argument_order"] = recorded["pair"]
        operands = tuple(by_key[tuple(key)] for key in order)
        row["before"] = [operand_state(shape) for shape in operands]
        row["query_started_at"] = controls.timestamp()
        try:
            query = row["query"] = probe.observe_common(*operands, known_empty=False)
        finally:
            row["query_finished_at"] = controls.timestamp()
            row["after"] = [operand_state(shape) for shape in operands]

        stable = row["before"] == row["after"] and checker_unchanged(query)
        row["operands_state_verified_unchanged"] = stable
        if reference and not raw_control_compatible(query, stable):
            raise ValueError("Recorded own-jacket control failed the raw compatibility prerequisite")
        row["numerical_conclusion_eligible"] = numerical_eligible(query, stable)
        row["status"] = "raw-control-passed" if reference else "source-diagnostic-completed"
    except Exception as exc:
        row["error"] = probe.error(exc)
        raise
    finally:
        row["finished_at"] = controls.timestamp()
        save_report(out, manifest, name, row)


def run(out):
    out.mkdir(exist_ok=False)
    manifest = {
        "schema_version": 1, "scope": "Two source-native 056 jacket interface diagnostics",
        "status": "failed", "eligible_final_verdict": False, "started_at": controls.timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
        "producer": probe.PRODUCER, "packet": probe.PACKET,
        "executing": {"packages": {}}, "inputs": {}, "outputs": {}, "unit_order": [],
        "pair_threshold_mm3": probe.PAIR_TOL, "witness_threshold_mm3": probe.WITNESS_TOL,
        "volume_absolute_tolerance_mm3": controls.VOLUME_TOL_MM3,
        "next_step": "Review these source-only observations before any further authorized experiment.",
    }
    try:
        design, history = verify_inputs(manifest)
        manifest["unit_order"].append("analytic-controls")
        reports = run_analytic_controls()
        save_report(out, manifest, "analytic-controls", reports)
        check_analytic_controls(reports)
        for keys, name, reference in (
                (CONTROL, "recorded-own-jacket-control", True),
                (PERSISTENT, "persistent-jacket", False)):
            manifest["unit_order"].append(name)
            query_pair(out, manifest, design, history, keys, name, reference)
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
