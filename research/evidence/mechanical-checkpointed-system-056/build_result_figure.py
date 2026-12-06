#!/usr/bin/env python3
"""Build the 056 result figure from immutable Git objects without running CAD."""

import argparse
from collections import Counter
import gzip
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import struct
import subprocess

PRODUCER = "ec3613b07d71b56f0af1f5e352ff44840919b4ca"
CONSUMER = "3c6a9e56c2b2158010849db401d04a96ad3782e5"
REPO = "https://github.com/pwdel/autonomous-crawler-lab"
RUN = "results/mechanical-r2/056-run-01/"
EVIDENCE = "research/evidence/mechanical-checkpointed-system-056/"
NOTEBOOK = "research/notebooks/mechanical-checkpointed-system-056.md"
CASE_NAMES = {
    "nominal-selected": "Selected assembly",
    "service-extraction": "Wired extraction",
    "worst-supplier-print-tolerance": "Raw supplier / print allowance",
    "old-box-negative-control": "Old housing",
    "commercial-comparator": "Unchanged commercial layout",
    "larger-pack-adverse": "4,000 mAh adverse pack",
}


def pair_key(row):
    return tuple(sorted(tuple(item) for item in row["pair"]))


def audit_pairs(report, design):
    interfaces = Counter()
    for error in report["errors"]:
        tack, other = sorted((part for part, _ in error["pair"]),
                             key=lambda part: not part.startswith("tack/"))
        instance = design["instances"][tack]
        printed_parent = design["routing"]["retention"]["trees"][instance["retainer"]]["anchor"]
        category = {instance["wire"]: "own_jacket", printed_parent: "own_printed_parent"}[other]
        assert error["error"] == "Invalid OCCT common result"
        interfaces[category] += 1
    return {
        "candidates": report["candidate_count"],
        "invalid_common": len(report["errors"]),
        "interfaces": dict(interfaces),
        "collisions": report["collisions"],
    }


def build(git, repo_dir):
    sources = {}

    def raw(path, commit=CONSUMER):
        data = subprocess.check_output(
            [git, "show", f"{commit}:{path}"], cwd=repo_dir,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        )
        sources[path] = {"commit": commit, "sha256": sha256(data).hexdigest(), "bytes": len(data)}
        return data

    def read(path):
        return json.loads(raw(path))

    protocol = raw(NOTEBOOK, PRODUCER).decode()
    hypothesis = protocol.split("## Hypothesis\n", 1)[1].split("\n\n", 1)[0]
    assert "selected assembly and wired service should pass" in hypothesis
    assert "raw supplier/print allowance, old housing, unchanged commercial housing layout and 4000 mAh adverse pack are expected to fail" in hypothesis
    native_source = raw("experiments/mechanical_r2_system_cad.py", PRODUCER)
    routing_source = raw("experiments/mechanical_r2_routing_support.py", PRODUCER)
    material_source = raw("experiments/mechanical_r2_material_plan.py", PRODUCER)
    assert b"EPS=1e-6" in native_source
    assert b"VOLUME_TOL=1e-7" in routing_source
    assert b"def audit(plan,sizes,tol=.002)" in material_source
    manifest = read(RUN + "manifest.json")
    report = read(RUN + "report.json")
    design = read(RUN + "design.json")
    cases = {case: read(RUN + f"cases/{case}.json") for case in CASE_NAMES}
    assert manifest["source_commit"] == PRODUCER and manifest["status"] == "executed"
    assert all(record["pass"] == report["cases"][case]["pass"] for case, record in cases.items())
    nominal = cases["nominal-selected"]
    service = cases["service-extraction"]
    reimport = nominal["reimport"]
    pair_reports = {"build/nominal/pairs": nominal["pairs"], "export/step-reimport": reimport["pair_report"]}
    journals = {phase: Counter() for phase in pair_reports}
    journal_errors = {phase: set() for phase in pair_reports}
    durations = {}
    for segment in range(1, 8):
        path = EVIDENCE + f"producer-environment/056-run-01-checkpoints/journal-{segment:08d}.jsonl"
        for line in raw(path).splitlines():
            event = json.loads(line)
            phase = event["phase"]
            if event["event"] == "phase-end":
                durations[phase] = event["elapsed_seconds"]
            if event["event"] == "pair-end" and phase in journals:
                journals[phase]["pairs"] += 1
                if event["query_error"]:
                    journal_errors[phase].add(pair_key(event))
    for phase, pair_report in pair_reports.items():
        assert journals[phase]["pairs"] == pair_report["candidate_count"]
        assert journal_errors[phase] == {pair_key(row) for row in pair_report["errors"]}

    native = audit_pairs(nominal["pairs"], design)
    roundtrip = audit_pairs(reimport["pair_report"], design)
    assert {pair_key(row) for row in native["collisions"]} == {pair_key(row) for row in roundtrip["collisions"]}

    step_path = "assembly.step.gz"
    step_count = gzip.decompress(raw(RUN + step_path)).count(b"MANIFOLD_SOLID_BREP(")
    imported_count = reimport["matched"] + len(reimport["extra"])
    assert step_count == imported_count == nominal["pairs"]["solid_count"]
    assert reimport["matched"] + len(reimport["missing"]) == step_count
    glb_path = "assembly.glb"
    glb = raw(RUN + glb_path)
    magic, version, size, json_size, chunk_type = struct.unpack_from("<4sIII4s", glb)
    assert (magic, version, size, chunk_type) == (b"glTF", 2, len(glb), b"JSON")
    glb_meshes = len(json.loads(glb[20:20 + json_size])["meshes"])
    output_hashes = {record["path"]: record["sha256"] for record in manifest["outputs"]}
    for path, actual in sources.items():
        if path.startswith(RUN) and path.removeprefix(RUN) in output_hashes:
            assert actual["sha256"] == output_hashes[path.removeprefix(RUN)]
    acquisition = read(EVIDENCE + "artifact-acquisition.json")

    material = nominal["materials"]
    assert len(material["failures"]) == 1
    part = material["failures"][0]["part"]
    cut = read(RUN + "cut-schedule.json")[part]
    bounds = cut["geometry"]["bounds_mm"]
    finish = [round(high - low, 6) for low, high in zip(*bounds)]
    failed_motions = {
        station: [motion for motion in station_record["motions"] if not motion["pass"]]
        for station, station_record in nominal["local_retention"]["stations"].items()
        if any(not motion["pass"] for motion in station_record["motions"])
    }
    sweeps = nominal["exterior"]["wheel_sweep"]
    service_fails = [operation for operation in service["checks"] if not operation["pass"]]
    local_access = service["local_access_with_neighbors"]
    retention = nominal["routing"]["retention"]
    assert all(nominal[key]["pass"] for key in ("coverage", "clearance", "routing", "printed_ligaments"))
    assert retention["pass"]
    units = len(read(RUN + "unit-schedule.json"))
    for name in ("cut-schedule.json", "unit-schedule.json"):
        assert sources[RUN + name]["sha256"] == output_hashes[name]

    raw_print = cases["worst-supplier-print-tolerance"]
    old_box = report["cases"]["old-box-negative-control"]
    commercial = report["cases"]["commercial-comparator"]
    adverse = cases["larger-pack-adverse"]
    positive = {"nominal-selected", "service-extraction"}
    return {
        "run": manifest["run_id"],
        "status": manifest["status"],
        "source_repository": REPO,
        "producer_commit": PRODUCER,
        "raw_consumer_commit": CONSUMER,
        "raw_sources": sources,
        "archive": {"sha256": acquisition["archive_sha256"], "bytes": acquisition["archive_bytes"]},
        "declared_hypothesis": hypothesis,
        "case_outcomes": {
            case: {"expected_pass": case in positive, "actual_pass": record["pass"]}
            for case, record in cases.items()
        },
        "selected_static_pass": report["selected_static_pass"],
        "wired_service_pass": report["wired_service_pass"],
        "fitted_screen_pass": report["fitted_screen_pass"],
        "physical_acceptance": report["physical_acceptance"],
        "control_observations": {
            "pocket_failures": len(raw_print["pocket_failures"]),
            "bore_failures": len(raw_print["bore_failures"]),
            "print_face_allowance_mm": raw_print["face_allowance_mm"],
            "old_box_collisions": old_box["collisions"],
            "old_box_containment_failures": old_box["outside"],
            "commercial_collisions": commercial["collisions"],
            "commercial_containment_failures": commercial["outside"],
            "larger_pack_collisions": len(adverse["collisions"]),
            "larger_pack_mate_mismatch": adverse["mating_mismatch"],
            "larger_pack_withdrawal_pass": adverse["withdrawal"]["pass"],
        },
        "thresholds": {"pair_outside_mm3": 1e-6, "guide_and_jacket_mm3": 1e-7,
                       "material_envelope_mm": 0.002, "cassette_clearance_mm": nominal["clearance"]["limit_mm"]},
        "pairs": {"nominal": native, "post_step": roundtrip,
                  "errors_in_both": len(set.intersection(*journal_errors.values()))},
        "step": {"original_solids": step_count, "imported_solids": imported_count,
                 "valid_import": reimport["valid"], "matched": reimport["matched"],
                 "unmatched_original": reimport["missing"], "unmatched_import": reimport["extra"],
                 "pass": reimport["pass"]},
        "materials": {"part": part, "failure": material["failures"][0],
                      "blank_mm": cut["descriptor"]["stock_part"]["cut_mm"], "finished_aabb_mm": finish},
        "local_retention_failures": failed_motions,
        "wheels": {"poses": len(sweeps["poses"]), "collisions": sweeps["collisions"], "scope": sweeps["scope"]},
        "wired_service": {"checks": len(service["checks"]), "failures": service_fails,
                          "local_with_neighbors": len(local_access),
                          "local_with_neighbors_failures": sum(not row["pass"] for row in local_access)},
        "witnesses": {
            "baseline_references": nominal["coverage"]["baseline_population"],
            "native_labels": nominal["coverage"]["actual_shapes"],
            "cassette_clearance_checks": len(nominal["clearance"]["distance_tests"]),
            "harness_cuts": nominal["routing"]["identity"]["required_cuts"],
            "harness_endpoints": nominal["routing"]["identity"]["required_endpoints"],
            "guide_features": retention["coverage"]["feature_count"],
            "tack_bands": retention["coverage"]["tack_count"],
            "retention_scope": retention["qualification"],
        },
        "delivery": {"manifest_inputs": len(manifest["inputs"]), "manifest_outputs": len(manifest["outputs"]),
                     "manifest_output_bytes": sum(record["bytes"] for record in manifest["outputs"]),
                     "custom_parts": report["parts"], "printed_stls": sum(p.endswith(".stl") for p in output_hashes),
                     "material_cuts": material["cut_count"], "stocks": material["blank_count"],
                     "units": units, "assembly_glb_meshes": glb_meshes},
        "journal_elapsed_s": {
            phase: durations[phase] for phase in ("build/native_shapes", "build/helper/routing",
                "build/nominal/pairs", "build/case/service-extraction", "export/step-reimport")
        },
    }


def render(data):
    elements = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="1100" viewBox="0 0 1240 1100" role="img" aria-labelledby="title desc">',
        '<title id="title">056 native assembly and wired service failed</title>',
        '<desc id="desc">Six recorded cases failed, against two predicted passes and four predicted failures. '
        'The figure summarizes native query errors, modeled overlaps, STEP correspondence, service and scoped coverage.</desc>',
        '<rect width="1240" height="1100" fill="#f4f5f2"/>',
        '<g font-family="Arial, sans-serif" fill="#18323e">',
    ]

    def line(x, y, label, size=17, *, bold=False, color="#18323e"):
        weight = 700 if bold else 400
        elements.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(label)}</text>')

    def box(x, y, width, height, *, fill="#ffffff"):
        elements.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="5" fill="{fill}"/>')

    red = "#8c3729"
    teal = "#216479"
    line(32, 48, "056 · Native assembly and wired service failed", 32, bold=True)
    line(32, 79, "Registered run 056-run-01 completed · selected fit, wired service and STEP gates failed", 20)
    box(32, 103, 1176, 294)
    line(49, 134, "Case", bold=True)
    line(334, 134, "Predicted", bold=True)
    line(452, 134, "Actual", bold=True)
    line(559, 134, "Recorded outcome", bold=True)
    controls = data["control_observations"]
    details = [
        "Native pairs, materials, local retention, exterior and STEP failed",
        f'{len(data["wired_service"]["failures"])} of {data["wired_service"]["checks"]} gating checks failed at 0 mm travel',
        f'{controls["pocket_failures"]} pocket and {controls["bore_failures"]} bore failures at {controls["print_face_allowance_mm"]:g} mm face allowance',
        f'{controls["old_box_collisions"]:,} overlaps · {controls["old_box_containment_failures"]:,} containment failures',
        f'{controls["commercial_collisions"]:,} overlaps · {controls["commercial_containment_failures"]:,} containment failures',
        f'{controls["larger_pack_collisions"]} overlaps · mating mismatch · withdrawal failed',
    ]
    for index, (name, label) in enumerate(CASE_NAMES.items()):
        y = 164 + 33 * index
        row = data["case_outcomes"][name]
        if index % 2 == 0:
            box(44, y - 20, 1150, 29, fill="#ecf0ed")
        line(49, y, label)
        line(334, y, "Pass" if row["expected_pass"] else "Fail")
        line(452, y, "Pass" if row["actual_pass"] else "Fail", bold=True, color=red)
        line(559, y, details[index])
    line(49, 376, "Four failure predictions matched. Their case verdicts alone do not qualify the controls or open Task 5.", 16)

    box(32, 414, 573, 377)
    box(621, 414, 587, 377)
    line(49, 445, "Selected native pairs and STEP", 21, bold=True)
    line(639, 445, "Selected material and motion failures", 21, bold=True)
    native, imported = data["pairs"]["nominal"], data["pairs"]["post_step"]
    inputs = [("Nominal", native), ("After STEP", imported)]
    for index, (label, pair_audit) in enumerate(inputs):
        y = 478 + 36 * index
        errors = pair_audit["invalid_common"]
        line(49, y, f'{label} · {errors} / {pair_audit["candidates"]:,} invalid Common results', bold=True, color=red)
        types = pair_audit["interfaces"]
        line(49, y + 17, f'Tack against own jacket {types["own_jacket"]} · against own printed parent {types["own_printed_parent"]}', 14)
    line(49, 558, "Modeled overlaps surviving STEP · outside allowance in mm³", 16, bold=True)
    collision_labels = ("PCB8 tray × post screw", "PV plug fork × fork screw", "Deck 0 × PCB10 tray")
    for index, (label, overlap) in enumerate(zip(collision_labels, native["collisions"], strict=True)):
        line(49, 583 + 23 * index, f'{label}   {overlap["outside_mm3"]:.8g} mm³')
    line(49, 657, "Native pair threshold 1e−6 mm³", 15)
    step = data["step"]
    line(49, 687, f'{step["original_solids"]:,} original / {step["imported_solids"]:,} imported · {step["matched"]:,} matched', 17, bold=True)
    label, index = step["unmatched_original"][0]
    line(49, 711, f'{label}[{index}] unmatched + {len(step["unmatched_import"])} valid imported solid unmatched', 15)
    line(49, 735, "Equal counts leave solid correspondence unresolved.", 15)

    material = data["materials"]
    line(639, 477, f'{material["part"]} · 1 envelope mismatch', bold=True)
    blank = " × ".join(f"{value:g}" for value in material["blank_mm"])
    finish = " × ".join(f"{value:g}" for value in material["finished_aabb_mm"])
    line(639, 500, f"Blank {blank} mm · finished {finish} mm", 16)
    line(639, 523, "Native envelope tolerance 0.002 mm", 15)
    motions = data["local_retention_failures"]["PCB9"]
    clash = motions[0]["failures"][0]["outside_mm3"]
    line(639, 553, f"PCB9 · {len(motions)} failed local motions", bold=True)
    line(639, 576, f"USB service tool hit at 0 mm ({clash:.2f} mm³) · 3 prerequisite failures", 15)
    wheels = data["wheels"]
    line(639, 606, f'{len(wheels["collisions"])} / {wheels["poses"]} steering proxy poses hit the chassis', bold=True)
    line(639, 629, "Mirrored ±30° steer · 0, +3, +6, +9, +12 mm stroke", 15)
    service = data["wired_service"]
    line(639, 659, f'{len(service["failures"])} / {service["checks"]} wired service checks failed', bold=True)
    line(639, 682, "PCB8 roof lift and PCB10 underside removal hit at 0 mm", 15)
    line(639, 705, f'{service["local_with_neighbors_failures"]} / {service["local_with_neighbors"]} separate installed-pose access restrictions', 15)
    line(639, 728, "Those local prisms are outside the wired service gate.", 15)

    box(32, 808, 1176, 154, fill="#e7efed")
    line(49, 841, "Passed checks within the failed selected case", 21, bold=True, color=teal)
    scope = data["witnesses"]
    line(49, 868, f'{scope["baseline_references"]:,} baseline references · {scope["native_labels"]:,} native labels reconciled · '
         f'{scope["cassette_clearance_checks"]} installed cassette distance checks at {data["thresholds"]["cassette_clearance_mm"]:g} mm', 17)
    line(49, 896, f'{scope["harness_cuts"]} harness cuts / {scope["harness_endpoints"]} endpoints · {scope["guide_features"]} guide features / '
         f'{scope["tack_bands"]} tack bands · guide and jacket tests at 1e−7 mm³', 17)
    line(49, 924, "Routing and retention witnesses are conditional static 1g model results. Physical qualification remains open.", 16)

    delivery = data["delivery"]
    line(32, 990, f'Delivery · {delivery["custom_parts"]:,} custom parts · {delivery["printed_stls"]} STLs · {delivery["material_cuts"]} cuts · '
         f'{delivery["stocks"]} stocks · {delivery["units"]} units · {delivery["assembly_glb_meshes"]:,} GLB meshes', 16, bold=True)
    line(32, 1020, f"Producer {PRODUCER}", 14)
    line(32, 1044, f"Raw results {CONSUMER} · {RUN.rstrip('/')}", 14, color=teal)
    line(32, 1068, "Per-file SHA-256 and checkpoint seconds are recorded in case-failure-summary.json.", 14)
    return "\n".join([*elements, "</g>", "</svg>"]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", default="git")
    parser.add_argument("--check", action="store_true", help="Compare regenerated bytes with the checked-in outputs.")
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    data = build(args.git, directory.parents[2])
    outputs = {
        "case-failure-summary.json": json.dumps(data, indent=2, sort_keys=True) + "\n",
        "native-case-summary.svg": render(data),
    }
    for name, output in outputs.items():
        path = directory / name
        if args.check:
            if path.read_text(encoding="utf-8") != output:
                raise SystemExit(f"Generated bytes differ: {path}")
        else:
            path.write_text(output, encoding="utf-8")
        print(f"{sha256(output.encode()).hexdigest()}  {path.name}")


if __name__ == "__main__":
    main()
