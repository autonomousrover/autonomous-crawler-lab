"""Compare one relocated source-native jacket pair with its archived global result."""
import argparse
import json
import math
import os
from pathlib import Path

from experiments import mechanical_r2_operand_state_probe as state_probe
from experiments import mechanical_r2_probe_controls as controls
from experiments import mechanical_r2_routing_support as support
from experiments import mechanical_r2_source_probe as source
from experiments.mechanical_r2_source_probe import operand_state


PAIR = source.PERSISTENT
MODULE_PATH = "experiments/mechanical_r2_pair_local_probe.py"
ARCHIVE_DIR = "research/evidence/mechanical-source-interface-062/attempt01"
ARCHIVE_CASE = "persistent-jacket.json"
ARCHIVE_HASHES = {
    ARCHIVE_CASE: "d29b61b10abfa3da4301e74529bdfc27db7d4a41a28fe70abd3bd9c15872e1b9",
    "manifest.json": "0bcb7d06d2cc010ebe91da192c9b6cdebb85eeaf5d99645661f3de1e02cafb6b",
}
ARCHIVE_RUN = "47793662979"
ARCHIVE_HEAD = "1c4ca68129f589d700a11d77c303585fb435838b"
ARCHIVE_SHAPE_COUNTS = {
    "TopAbs_COMPOUND": 1, "TopAbs_SOLID": 1, "TopAbs_SHELL": 1, "TopAbs_FACE": 2,
    "TopAbs_WIRE": 2, "TopAbs_EDGE": 8, "TopAbs_VERTEX": 16,
}
ROOT_MAX_DIMENSION = {
    **state_probe.DIMENSIONS,
    "TopAbs_COMPOUND": 3, "TopAbs_COMPSOLID": 3, "TopAbs_SHELL": 2, "TopAbs_WIRE": 1,
}
PLACEMENT_FLAGS = (
    "pass", "valid", "requested_translation", "shared_topology", "exact_inverse", "input_unchanged",
)


def load_archived_global(manifest):
    files = {}
    for name, expected in ARCHIVE_HASHES.items():
        relative = f"{ARCHIVE_DIR}/{name}"
        data = (source.probe.ROOT / relative).read_bytes()
        digest = source.probe.require_digest(data, expected, relative)
        manifest["archived_inputs"][relative] = {"sha256": digest, "bytes": len(data)}
        files[name] = json.loads(data)

    archive_manifest = files["manifest.json"]
    if (archive_manifest["run_id"] != ARCHIVE_RUN or archive_manifest["source_commit"] != ARCHIVE_HEAD
            or archive_manifest["producer"] != source.probe.PRODUCER
            or archive_manifest["packet"] != source.probe.PACKET
            or archive_manifest["status"] != "diagnostic-completed"
            or archive_manifest["eligible_final_verdict"] is not False
            or archive_manifest["outputs"][ARCHIVE_CASE] != ARCHIVE_HASHES[ARCHIVE_CASE]):
        raise ValueError("Archived global experiment identity does not match 062")

    case = files[ARCHIVE_CASE]
    order = [list(key) for key in PAIR]
    query = case["query"]
    if (case["status"] != "source-diagnostic-completed"
            or case["recorded_native"] != {"pair": order, "error": "Invalid OCCT common result"}
            or case["source_argument_order"] != order
            or case["operands_state_verified_unchanged"] is not True
            or case["before"] != case["after"] or len(case["before"]) != 2
            or len(case["setup"]) != 2
            or case["eligible_final_verdict"] is not False
            or case["numerical_conclusion_eligible"] is not False
            or not source.checker_unchanged(query) or query["raw"]["valid"] is not False
            or query["raw"]["shape_counts"] != ARCHIVE_SHAPE_COUNTS
            or query["raw_dimension"] != 3 or query["raw_result_type"] != source.COMPOUND_TYPE
            or query["gross_mm3"] is not None or query["exceeds_pair_threshold"] is not None
            or query["errors"] != ["ValueError: Invalid raw OCCT Common"]):
        raise ValueError("Archived global result differs from the preserved persistent failure")
    manifest["archived_run"] = {"run_id": ARCHIVE_RUN, "source_commit": ARCHIVE_HEAD}
    return case


def compare_properties(fresh, archived):
    actual = [value for row in fresh["central_inertia_mm5"] for value in row]
    recorded = [value for row in archived["central_inertia_mm5"] for value in row]
    inertia_distance = math.dist(actual, recorded)
    inertia_limit = 1e-7 + 1e-9 * math.hypot(*recorded)
    return {
        "strict_edge": source.probe.strict_edge(fresh, archived),
        "inertia_mm5": inertia_distance,
        "inertia_limit_mm5": inertia_limit,
        "inertia_matches": len(actual) == len(recorded) == 9 and math.isfinite(inertia_distance)
        and math.isfinite(inertia_limit) and inertia_distance <= inertia_limit,
    }


def check_archived_context(row, archive, order):
    by_key = dict(zip(PAIR, row["original_before"], strict=True))
    row["archived_semantic_comparison"] = comparisons = []
    for key, recorded in zip(order, archive["before"], strict=True):
        fresh = by_key[key]
        properties = compare_properties(fresh["properties"], recorded["properties"])
        comparison = {
            "key": list(key), **properties,
            "same_root_type": fresh["root_type"] == recorded["root_type"],
            "same_free": fresh["free"] is recorded["free"],
            "same_placement": fresh.get("placement") == recorded.get("placement"),
        }
        comparisons.append(comparison)
        if not all(comparison[field] for field in (
                "strict_edge", "inertia_matches", "same_root_type", "same_free", "same_placement")):
            raise ValueError(f"Fresh source context differs from archived global operand: {key}")

    if "setup" in archive:
        source.check_setup(archive["setup"], PAIR)
        row["archived_owner_comparison"] = owners = []
        for fresh, recorded in zip(row["setup"], archive["setup"], strict=True):
            fields = ("count", "root_type", "free", "owner_state", "owner_free",
                      "occurrence_paths", "selected_state", "datum_mm")
            matched = all(fresh[field] == recorded[field] for field in fields)
            properties = compare_properties(fresh["owner_properties"], recorded["owner_properties"])
            owners.append({"key": fresh["key"], "same_context": matched, **properties})
            if not (matched and properties["strict_edge"] and properties["inertia_matches"]):
                raise ValueError(f"Fresh owner context differs from archived global setup: {fresh['key']}")


def verify_placement(proof, delta):
    residual = proof["residual"]
    limits = proof["limits"]
    fields = {"volume_mm3", "centre_mm", "bounds_mm", "inertia_mm5"}
    if (any(proof.get(flag) is not True for flag in PLACEMENT_FLAGS) or proof["datum_mm"] != delta
            or residual.keys() != fields or limits.keys() != fields
            or not all(math.isfinite(residual[key]) and math.isfinite(limits[key])
                       and 0 <= residual[key] <= limits[key] for key in fields)):
        raise ValueError("Pair-local placement did not preserve verified rigid translation")


def relocate_pair(row, original):
    tack = row["original_before"][1]["properties"]["com_mm"]
    if len(tack) != 3 or not all(math.isfinite(value) for value in tack):
        raise ValueError("The fresh tack COM is not a finite three-axis location")
    delta = row["delta_mm"] = [-value for value in tack]
    transform = support.pose(delta)
    row["placement"] = placements = []
    local = []
    try:
        for key, shape in zip(PAIR, original, strict=True):
            try:
                moved, proof = support.locate(shape, transform, delta)
            except Exception as exc:
                placements.append({"key": list(key), "error": source.probe.error(exc)})
                raise
            placements.append(proof)
            verify_placement(proof, delta)
            local.append(moved)
    finally:
        row["original_after_placement"] = [operand_state(shape) for shape in original]
    if row["original_before"] != row["original_after_placement"]:
        raise ValueError("Original operand state changed during verified relocation")
    return tuple(local)


def serialize_result(shape):
    return state_probe.serialize_operand(shape)


def observe_local(out, manifest, row, original, local, order):
    row["local_before"] = [operand_state(shape) for shape in local]
    by_key = dict(zip(PAIR, local, strict=True))
    retained = []
    errors = []
    row["query_started_at"] = controls.timestamp()
    try:
        row["query"] = source.probe.observe_common(
            *(by_key[key] for key in order), known_empty=False, retained=retained)
    except Exception as exc:
        errors.append(source.probe.error(exc))
    finally:
        row["query_finished_at"] = controls.timestamp()
        for name, operands in (("local_after", local), ("original_after_query", original)):
            try:
                row[name] = [operand_state(shape) for shape in operands]
            except Exception as exc:
                errors.append(f"{name}: {source.probe.error(exc)}")

    try:
        if len(retained) != 1:
            raise ValueError("Expected exactly one retained native Common result")
        artifact = row["raw_common_brep"] = state_probe.retain_bytes(
            out, manifest, "pair-local-common.brep", serialize_result(retained[0]))
        fingerprint = row.get("query", {}).get("raw", {}).get("fingerprint")
        if fingerprint != artifact["sha256"]:
            raise ValueError("Raw observation fingerprint is missing or differs from retained Common BREP")
    except Exception as exc:
        row["raw_common_error"] = source.probe.error(exc)
        errors.append(row["raw_common_error"])
    if errors:
        row["evidence_errors"] = errors
        raise ValueError("Pair-local query or evidence capture did not complete")


def coherent_raw_observation(query):
    raw = query.get("raw", {})
    counts = raw.get("shape_counts")
    root = query.get("raw_result_type")
    if not isinstance(root, str) or not isinstance(counts, dict):
        return False
    root = root.removeprefix("TopAbs_ShapeEnum.")
    if (root not in counts or any(kind not in ROOT_MAX_DIMENSION
                                  or type(count) is not int or count <= 0
                                  for kind, count in counts.items())):
        return False
    dimension = max(state_probe.DIMENSIONS.get(kind, -1) for kind in counts)
    if (type(query.get("raw_dimension")) is not int or query["raw_dimension"] != dimension
            or dimension > ROOT_MAX_DIMENSION[root]
            or "gross_mm3" not in query or "exceeds_pair_threshold" not in query):
        return False

    valid = raw.get("valid")
    if query["gross_mm3"] is not None:
        return source.numerical_eligible(query, stable=True)
    if query["exceeds_pair_threshold"] is not None:
        return False
    if valid is True:
        return dimension == -1 and query.get("errors") == [source.UNCERTIFIED]
    return valid is False and query.get("errors") == ["ValueError: Invalid raw OCCT Common"]


def run_pair(out, manifest, design, history, archive):
    row = {"status": "failed", "started_at": controls.timestamp(), "eligible_final_verdict": False,
           "representation_conclusion_eligible": False, "numerical_conclusion_eligible": False}
    try:
        recorded = source.probe.recorded_pair(history, *PAIR)
        if recorded != archive["recorded_native"] or recorded["pair"] != archive["source_argument_order"]:
            raise ValueError("Frozen native argument order differs from the archived comparison")
        row["source_argument_order"] = recorded["pair"]
        order = [tuple(key) for key in recorded["pair"]]
        global_query = archive["query"]
        row["archived_global"] = {
            "valid": global_query["raw"]["valid"], "dimension": global_query["raw_dimension"],
            "shape_counts": global_query["raw"]["shape_counts"], "accepted_mm3": global_query["gross_mm3"],
        }

        original, setup = source.construct_source_pair(design, *PAIR)
        row["setup"] = setup
        source.check_setup(setup, PAIR)
        row["original_before"] = [operand_state(shape) for shape in original]
        check_archived_context(row, archive, order)
        local = relocate_pair(row, original)
        observe_local(out, manifest, row, original, local, order)
        query = row["query"]
        stable = (row["original_before"] == row["original_after_query"]
                  and row["local_before"] == row["local_after"] and source.checker_unchanged(query))
        row["operands_state_verified_unchanged"] = stable
        row["representation_conclusion_eligible"] = stable and coherent_raw_observation(query)
        row["numerical_conclusion_eligible"] = (
            row["representation_conclusion_eligible"] and source.numerical_eligible(query, stable))
        row["status"] = "source-diagnostic-completed"
    except Exception as exc:
        row["error"] = source.probe.error(exc)
        raise
    finally:
        row["finished_at"] = controls.timestamp()
        source.save_report(out, manifest, "pair-local", row)


def run(out):
    out.mkdir(exist_ok=False)
    manifest = {
        "schema_version": 1, "scope": "One verified pair-local persistent source-native diagnostic",
        "status": "failed", "eligible_final_verdict": False, "started_at": controls.timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
        "producer": source.probe.PRODUCER, "packet": source.probe.PACKET,
        "executing": {"packages": {}}, "inputs": {}, "archived_inputs": {}, "outputs": {},
        "unit_order": [], "pair_threshold_mm3": source.probe.PAIR_TOL,
        "witness_threshold_mm3": source.probe.WITNESS_TOL,
        "limitation": "One local native query is compared with an independent archived global run. Call-order effects remain possible.",
    }
    try:
        design, history = source.verify_inputs(manifest)
        manifest["inputs"][MODULE_PATH] = source.probe.digest((source.probe.ROOT / MODULE_PATH).read_bytes())
        archive = load_archived_global(manifest)
        manifest["unit_order"].append("analytic-controls")
        reports = source.run_analytic_controls()
        source.save_report(out, manifest, "analytic-controls", reports)
        source.check_analytic_controls(reports)
        manifest["unit_order"].append("persistent-jacket-pair-local")
        run_pair(out, manifest, design, history, archive)
        manifest["status"] = "diagnostic-completed"
        return 0
    except Exception as exc:
        manifest["error"] = source.probe.error(exc)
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
