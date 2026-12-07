"""Run a bounded RootSolid and three-pair source-native interface corpus."""
import argparse
import math
import os
from pathlib import Path

from experiments import mechanical_r2_operand_state_probe as state_probe
from experiments import mechanical_r2_pair_local_probe as pair_local
from experiments import mechanical_r2_probe_controls as controls
from experiments import mechanical_r2_routing_support as support
from experiments import mechanical_r2_source_probe as source
from experiments.mechanical_r2_source_probe import operand_state


PCB8 = (("PCB8/PCB8-tray", 0), ("dock/PCB8-post0-screw", 0))
JACKET = source.CONTROL
PARENT = (("J1524/J1524-tray", 0), ("tack/cut-023-2", 0))
PCB8_GROSS_MM3 = 0.011918107087989722
PCB8_PRESERVATION_MM3 = 1e-7 + 1e-6 * PCB8_GROSS_MM3
MODULE_PATH = "experiments/mechanical_r2_interface_corpus.py"
HISTORICAL_CASES = (
    ("pcb8-positive", PCB8), ("own-jacket-reference", JACKET), ("j1524-full-parent", PARENT),
)
SOLID = "TopAbs_SOLID"


def construct_analytic_pair(name, penetration):
    import build123d as b

    return (b.Solid.make_box(1, .1, .1),
            b.Solid.make_box(1, .1, .1).translate((1 - penetration, 0, 0)))


def select_owned_solid(design, key, owner, context):
    solids = owner.solids()
    frozen = design.packet_properties[key[0]]
    geometry = source.owned.geometry_properties(owner)
    match = pair_local.compare_properties(geometry, frozen)
    receipt = {
        "key": list(key), "count": len(solids), "expected_count": 1,
        "owner_retained": not owner.wrapped.IsNull(), "owner_label": key[0],
        "owner_matches_frozen": match["strict_edge"] and match["inertia_matches"],
        "owner_properties": geometry, "frozen_owner_properties": frozen,
        "owner_property_comparison": match, "owner_state": source.probe.occurrence_state(owner.wrapped),
        "owner_free": owner.wrapped.Free(), "child_is_same": False, **context,
    }
    selected = None
    if 0 <= key[1] < len(solids):
        selected = solids[key[1]]
        wrapped = selected.wrapped
        paths = [list(path) for path, child in source.probe.native_occurrences(owner.wrapped)
                 if child.IsSame(wrapped)]
        receipt.update(root_type=wrapped.ShapeType().name, free=wrapped.Free(),
                       occurrence_paths=paths, child_is_same=len(paths) == 1,
                       selected_state=source.probe.occurrence_state(wrapped))
    return selected, receipt


def native_placement_verified(proof, datum):
    try:
        pair_local.verify_placement(proof, datum)
    except (KeyError, TypeError, ValueError):
        return False
    return True


def construct_source_pair(design, first, second):
    keys = first, second
    if keys == JACKET:
        pair, setup = source.construct_source_pair(design, first, second)
        for receipt in setup:
            match = pair_local.compare_properties(
                receipt["owner_properties"], receipt["frozen_owner_properties"])
            receipt["owner_property_comparison"] = match
            receipt["owner_matches_frozen"] = (
                receipt["owner_matches_frozen"] and match["strict_edge"] and match["inertia_matches"])
        return pair, setup

    setup = source.owned.PairSetup()
    if keys == PCB8:
        from experiments import mechanical_r2_cad as cad

        for key in keys:
            descriptor = design["instances"][key[0]]
            if descriptor.get("integral_guides") or descriptor.get("drill_y"):
                raise ValueError(f"Unexpected helper-owned PCB8 descriptor: {key[0]}")
        labels = {key[0] for key in keys}
        if any(set(contact["pair"]) == labels for contact in design["contacts"]):
            raise ValueError("PCB8 source guard unexpectedly has a contact allowance")
        owners = [cad.native(design["instances"][key[0]]) for key in keys]
        contexts = [{"placement_verified": True, "construction_recipe": "frozen installed cad.native",
                     "datum_mm": design["instances"][key[0]]["xyz"]} for key in keys]
    elif keys == PARENT:
        parent, wire, seat = source.probe.seat_for(design, first, second)
        datum = parent["xyz"]
        original = support.local_parent(parent)
        setup.parents.append(original)
        full_parent, parent_placement = support.locate(original, support.pose(datum), datum)
        tack, tack_placement = support.placed_tack(wire, seat["at"], datum)
        owners = [full_parent, tack]
        contexts = [
            {"construction_recipe": "full local_parent then locate at the frozen datum",
             "construction_validation": "substrate/rib construction and native material coverage",
             "placement_verified": native_placement_verified(parent_placement, datum),
             "initial_placement": parent_placement, "datum_mm": datum},
            {"construction_recipe": "placed_tack from the frozen two-sector seat",
             "placement_verified": native_placement_verified(tack_placement, datum),
             "initial_placement": tack_placement, "datum_mm": datum, "seat": seat},
        ]
    else:
        raise ValueError("Unexpected source pair outside the fixed corpus")

    setup.parents.extend(owners)
    operands = []
    for key, owner, context in zip(keys, owners, contexts, strict=True):
        selected, receipt = select_owned_solid(design, key, owner, context)
        operands.append(selected)
        setup.append(receipt)
    return tuple(operands), setup


def serialize_result(shape):
    return state_probe.serialize_operand(shape)


def snapshot(pair):
    return [operand_state(shape) for shape in pair]


def require_solid_roots(states):
    if len(states) != 2 or any(state["root_type"] != SOLID for state in states):
        raise ValueError("The corpus requires two actual native solid roots")


def relocate(row, originals):
    com = row["original_before"][1]["properties"]["com_mm"]
    if len(com) != 3 or not all(math.isfinite(value) for value in com):
        raise ValueError("The second operand COM is not finite in all three axes")
    delta = row["delta_mm"] = [-value for value in com]
    pose = support.pose(delta)
    row["placement"] = placements = []
    local = []
    try:
        for index, shape in enumerate(originals):
            try:
                moved, proof = support.locate(shape, pose, delta)
            except Exception as exc:
                placements.append({"operand_index": index, "error": source.probe.error(exc)})
                raise
            placements.append(proof)
            pair_local.verify_placement(proof, delta)
            local.append(moved)
    finally:
        row["original_after_placement"] = snapshot(originals)
    if row["original_before"] != row["original_after_placement"]:
        raise ValueError("Original source state changed during relocation")
    return tuple(local)


def observe_case(out, manifest, name, row, originals, local, order, known_empty):
    row["query_started_at"] = controls.timestamp()
    retained = []
    errors = []
    try:
        row["query"] = source.probe.observe_common(
            *(local[index] for index in order), known_empty=known_empty, retained=retained)
    except Exception as exc:
        errors.append(source.probe.error(exc))
    finally:
        row["query_finished_at"] = controls.timestamp()
        for label, pair in (("local_after", local), ("original_after_query", originals)):
            try:
                row[label] = snapshot(pair)
            except Exception as exc:
                errors.append(f"{label}: {source.probe.error(exc)}")

    try:
        if len(retained) != 1:
            raise ValueError("Expected exactly one retained raw Common result")
        artifact = row["raw_common_brep"] = state_probe.retain_bytes(
            out, manifest, f"{name}-common.brep", serialize_result(retained[0]))
        if row.get("query", {}).get("raw", {}).get("fingerprint") != artifact["sha256"]:
            raise ValueError("Raw Common fingerprint is missing or differs from retained BREP")
    except Exception as exc:
        row["raw_common_error"] = source.probe.error(exc)
        errors.append(row["raw_common_error"])
    if errors:
        row["evidence_errors"] = errors
        raise ValueError("Raw Common query or endpoint evidence did not complete")


def historical_order(row, history, keys):
    recorded = row["recorded_native"] = source.probe.recorded_pair(history, *keys)
    if keys == PARENT:
        correct = recorded.get("error") == "Invalid OCCT common result"
    else:
        expected = PCB8_GROSS_MM3 if keys == PCB8 else 0
        correct = recorded.get("gross_mm3") == expected and "error" not in recorded
    if not correct:
        raise ValueError("Frozen pair outcome differs from the preregistered historical context")
    row["source_argument_order"] = recorded["pair"]
    return tuple(keys.index(tuple(key)) for key in recorded["pair"])


def check_case(row, name, expected):
    query = row["query"]
    stable = (row["original_before"] == row["original_after_query"]
              and row["local_before"] == row["local_after"] and source.checker_unchanged(query))
    row["operands_state_verified_unchanged"] = stable
    coherent = stable and pair_local.coherent_raw_observation(query)
    row["representation_conclusion_eligible"] = coherent
    row["numerical_conclusion_eligible"] = coherent and source.numerical_eligible(query, stable)
    if not coherent:
        raise ValueError("Native observation is incomplete or operand state changed")

    volume = query["gross_mm3"]
    if name.startswith("analytic-"):
        if (not row["numerical_conclusion_eligible"]
                or not math.isclose(volume, expected, abs_tol=controls.VOLUME_TOL_MM3, rel_tol=0)
                or query["exceeds_pair_threshold"] is not (expected > source.probe.PAIR_TOL)):
            raise ValueError("Solid-root analytic control did not match its preserved measurement")
    elif name == "pcb8-positive":
        if (not row["numerical_conclusion_eligible"] or volume <= source.probe.PAIR_TOL
                or abs(volume - PCB8_GROSS_MM3) > PCB8_PRESERVATION_MM3):
            raise ValueError("PCB8 positive volume did not satisfy the preservation gate")
    elif name == "own-jacket-reference":
        if not source.raw_control_compatible(query, stable):
            raise ValueError("Own-jacket reference did not satisfy the raw compatibility gate")


def run_case(out, manifest, name, design, history, keys=None, analytic=None):
    row = {"status": "failed", "started_at": controls.timestamp(), "eligible_final_verdict": False,
           "representation_conclusion_eligible": False, "numerical_conclusion_eligible": False}
    try:
        source.save_report(out, manifest, f"{name}-started", {
            "case": name, "started_at": row["started_at"], "eligible_final_verdict": False})
        expected = None
        if keys is None:
            analytic_name, penetration, expected = analytic
            row["expected_mm3"] = expected
            originals = construct_analytic_pair(analytic_name, penetration)
            order = (0, 1)
        else:
            order = historical_order(row, history, keys)
            originals, setup = construct_source_pair(design, *keys)
            row["setup"] = setup
            source.check_setup(setup, keys)
            if keys == JACKET:
                row["source_context"] = "Frozen jacket tube and placed tack"
            elif keys == PARENT:
                row["source_context"] = "Unclipped full printed parent; historical clip versus fallback unrecorded"
            else:
                row["source_context"] = "Unclipped frozen descriptor parts and no allowance"
        row["original_before"] = snapshot(originals)
        require_solid_roots(row["original_before"])
        source.save_report(out, manifest, f"{name}-constructed", {
            "case": name, "constructed_at": controls.timestamp(), "setup": row.get("setup"),
            "original_before": row["original_before"], "eligible_final_verdict": False})

        local = relocate(row, originals)
        row["local_before"] = snapshot(local)
        require_solid_roots(row["local_before"])
        source.save_report(out, manifest, f"{name}-query-ready", {
            "case": name, "ready_at": controls.timestamp(), "delta_mm": row["delta_mm"],
            "placement": row["placement"], "local_before": row["local_before"],
            "eligible_final_verdict": False})
        observe_case(out, manifest, name, row, originals, local, order, known_empty=expected == 0)
        check_case(row, name, expected)
        row["status"] = "source-diagnostic-completed" if keys == PARENT else "control-passed"
    except Exception as exc:
        row["error"] = source.probe.error(exc)
        row["numerical_conclusion_eligible"] = False
        raise
    finally:
        row["finished_at"] = controls.timestamp()
        source.save_report(out, manifest, name, row)


def run(out):
    out.mkdir(exist_ok=False)
    manifest = {
        "schema_version": 1, "scope": "Bounded genuine Solid-root controls and three source interfaces",
        "status": "failed", "eligible_final_verdict": False, "started_at": controls.timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
        "producer": source.probe.PRODUCER, "packet": source.probe.PACKET,
        "executing": {"packages": {}}, "inputs": {}, "outputs": {}, "unit_order": [],
        "pair_threshold_mm3": source.probe.PAIR_TOL, "witness_threshold_mm3": source.probe.WITNESS_TOL,
        "pcb8_expected_gross_mm3": PCB8_GROSS_MM3, "pcb8_preservation_limit_mm3": PCB8_PRESERVATION_MM3,
        "limitation": "Full source parents are measured without the unrecorded historical clipping context.",
    }
    try:
        design, history = source.verify_inputs(manifest)
        for path in (pair_local.MODULE_PATH, MODULE_PATH):
            manifest["inputs"][path] = source.probe.digest((source.probe.ROOT / path).read_bytes())

        for analytic_name, (penetration, expected) in source.owned.CASES.items():
            name = f"analytic-{analytic_name}"
            manifest["unit_order"].append(name)
            run_case(out, manifest, name, design, history, analytic=(analytic_name, penetration, expected))
        for name, keys in HISTORICAL_CASES:
            manifest["unit_order"].append(name)
            run_case(out, manifest, name, design, history, keys=keys)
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
