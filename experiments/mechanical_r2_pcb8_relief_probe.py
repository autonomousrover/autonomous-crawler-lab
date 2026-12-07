"""Run the explicitly selected nominal PCB8 relief diagnostic."""
import argparse
from contextvars import ContextVar
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
from types import SimpleNamespace

from experiments import mechanical_r2_gnss_finish_probe as gnss
from experiments import mechanical_r2_interface_probe as historical
from experiments import mechanical_r2_probe_controls as controls


MODE = "native-pcb8-relief068-attempt01"
STAGE = "mechanical-pcb8-relief-068"
PINSET = f"configs/dispatch/{MODE}-inputs.json"
PREREG = f"research/evidence/{STAGE}/preregistration"
SCOPE = f"{PREREG}/scope.json"
WITNESSES = f"{PREREG}/pcb8-protected-witness-contract.json"
METHOD = f"{PREREG}/clearance-method.json"
SCOPE_SHA = "6d75f9b5b70525c813dda3d42028df257212c2a0a24a8b4d98e71360681baf1c"
WITNESS_SHA = "570c4e928b7a68466198a6d64cc0ae0b7673f4328407a02fe94f91ecca25c293"
METHOD_SHA = "e042147d256f3cf8f52ed3c23a3c33768868979b3400a9423b11378afac094e8"
POSITIVE_MANIFEST = "research/evidence/mechanical-source-positive-065/attempt01/manifest.json"
POSITIVE_SHA = "dd5a6a7e8b75ee5dcc292fb77c7656c9644047532ce83e072fd031318d1f49fd"
SUPPLEMENTS = {
    *controls.SOURCE_PATHS, SCOPE, WITNESSES, METHOD, POSITIVE_MANIFEST,
    "experiments/mechanical_r2_gnss_finish_probe.py",
    "experiments/mechanical_r2_pcb8_relief_probe.py",
    "experiments/mechanical_r2_pcb8_relief_material.py",
    "experiments/mechanical_r2_interface_corpus.py",
    "experiments/mechanical_r2_operand_state_probe.py",
    "experiments/mechanical_r2_owned_controls.py",
    "experiments/mechanical_r2_pair_local_probe.py",
    "experiments/mechanical_r2_source_probe.py",
}
DISTANCE_CONTROLS = ("disjoint", "contained-forward", "contained-reverse")
SOLID = "TopAbs_SOLID"
EMPTY = {"TopAbs_COMPOUND": 1}
UNCERTIFIED = "Unbounded volume or empty result without certified separation/contact"
COMPRESSED_TOTAL = 8 * 1024**2
MANIFEST_RESERVE = 128 * 1024
GZIP_MAX = 4 * 1024**2
CASE_EXPANDED_MAX = 32 * 1024**2
EXPANDED_TOTAL = 96 * 1024**2
COLLECTOR_SECONDS = 240
ACTIVE = ContextVar("pcb8_relief_evidence", default=None)


def identity(pinset_sha256, source_commit):
    return dict(mode=MODE, pinset_sha256=pinset_sha256, source_commit=source_commit,
                head_commit=os.environ.get("GITHUB_SHA"), run_id=os.environ.get("GITHUB_RUN_ID"),
                eligible_final_verdict=False, stage064_analytic_gate="failed-not-replaced")


def read_pins(inputs, manifest):
    head = manifest["head_commit"]
    parent = manifest["source_commit"]
    digest = manifest["pinset_sha256"]
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REF") != f"refs/heads/dispatch/mechanical-r2/{MODE}"
            or not all(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value)
                       for value in (head, parent))
            or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)):
        raise ValueError("Missing reviewed hosted PCB8 source and pinset binding")
    if inputs.command("rev-list", "--parents", "-n", "1", "HEAD").decode().split() != [head, parent]:
        raise ValueError("PCB8 checkout does not match the registered marker and source parent")
    if inputs.command("diff-tree", "--no-commit-id", "--name-status", "-r", head).decode().splitlines() != [
            f"A\tconfigs/dispatch/{MODE}-request.json"]:
        raise ValueError("PCB8 marker does not contain exactly its request")
    data = gnss.checkout_file(PINSET).read_bytes()
    historical.require_digest(data, digest, PINSET)
    if data != inputs.command("cat-file", "blob", f"{parent}:{PINSET}"):
        raise ValueError("PCB8 pinset differs from the reviewed parent")
    pins = json.loads(data)
    if (set(pins) != {"schema_version", "mode", "frozen_hashes", "supplemental_current"}
            or type(pins["schema_version"]) is not int or pins["schema_version"] != 1
            or pins["mode"] != MODE or set(pins["supplemental_current"]) != SUPPLEMENTS):
        raise ValueError("Unexpected PCB8 pinset schema")
    return pins


def verify_inputs(manifest):
    inputs = historical.Inputs("git")
    inputs.env["GIT_NO_REPLACE_OBJECTS"] = "1"
    pins = read_pins(inputs, manifest)
    manifest["frozen_input_hashes"] = inputs.hashes
    design, tools, geometry = gnss.archive(inputs)
    manifest["archived_runtime_tools"] = tools
    packet_properties = json.loads(inputs.packet("native-properties.json"))["instances"]
    history = json.loads(inputs.packet("cases/nominal-selected.json"))["pairs"]
    if len(inputs.hashes) != 30 or inputs.hashes != pins["frozen_hashes"]:
        raise ValueError("PCB8 frozen input map differs from the registered 30 identities")
    expected = {path: inputs.hashes[f"{historical.PRODUCER}:{path}"] for path in geometry}
    for path, (old, new) in gnss.REPLACEMENTS.items():
        if expected[path] != old:
            raise ValueError(f"PCB8 archived replacement source differs: {path}")
        expected[path] = new
    if expected.keys() & pins["supplemental_current"].keys():
        raise ValueError("Supplemental PCB8 pins overlap producer geometry")
    expected.update(pins["supplemental_current"])
    observed = manifest["executing_source_hashes"] = {}
    contracts = {}
    contract_pins = {SCOPE: SCOPE_SHA, WITNESSES: WITNESS_SHA, METHOD: METHOD_SHA,
                     POSITIVE_MANIFEST: POSITIVE_SHA}
    for path, digest in sorted(expected.items()):
        data = gnss.checkout_file(path).read_bytes()
        observed[path] = historical.require_digest(data, digest, path)
        if path in contract_pins:
            historical.require_digest(data, contract_pins[path], path)
            contracts[path] = json.loads(data)
    gnss.check_imports(observed)
    scope = contracts[SCOPE]
    positive = contracts[POSITIVE_MANIFEST]
    keys = tuple(tuple(item) for item in scope["operand_order"])
    recorded = historical.recorded_pair(history, *keys)
    if (scope["id"] != STAGE or scope["eligible_final_verdict"] is not False
            or positive["run_id"] != str(scope["baseline"]["archived_positive_run"])
            or positive["status"] != "diagnostic-completed"
            or recorded["pair"] != scope["operand_order"]
            or recorded.get("gross_mm3") != .011918107087989722):
        raise ValueError("PCB8 frozen pair or archived positive identity differs")
    declared = scope["witness_contract"]["selected_for_each_arm"]
    selection = {"tray_probes": declared["tray_probes"],
                 "tower_bands_z_mm": declared["tower_bands_z_mm"],
                 "screw_contains": declared["actual_screw_contains"]}
    box = scope["whole_tray_delta"]["intended_corner_envelope_mm"]
    return SimpleNamespace(
        design=design, packet_properties=packet_properties, history=history,
        witness_data=contracts[WITNESSES], witness_contract_sha256=WITNESS_SHA,
        scope_data=scope, scope_sha256=SCOPE_SHA, witness_tier="native-local-tray-material",
        selected_by_arm={name: dict(selection) for name in ("nominal", "adverse")},
        delta_tier="native-whole-tray-delta", expected_loss_mm3=.33380143067154877,
        delta_tolerance_mm3=1e-6, loss_box={"lower_mm": box["lower"], "size_mm": box["size"]},
    )


def verify_runtime(manifest):
    gnss.verify_runtime(manifest)


def material_module():
    from experiments import mechanical_r2_pcb8_relief_material as material

    active = ACTIVE.get()
    if active is not None:
        gnss.check_imports(active.manifest["executing_source_hashes"])
    return material


def capture_state(owners, operands):
    active = ACTIVE.get()
    return material_module().capture_state(
        owners, operands, retain_brep=active.retain_brep if active else None,
        retain_report=active.retain_report if active else None)


def build_pair(context, arm):
    return material_module().build_pair(context, arm)


def verify_protected_witnesses(context, owners, operands, *, arm):
    return material_module().verify_protected_witnesses(context, owners, operands, arm=arm)


def verify_arm_delta(context, nominal_pair, adverse_pair):
    return material_module().verify_arm_delta(context, nominal_pair, adverse_pair)


def new_extrema():
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    return BRepExtrema_DistShapeShape()


def build_distance_control(name):
    import build123d as b

    if name == "disjoint":
        solids = (b.Solid.make_box(1, 1, 1), b.Solid.make_box(1, 1, 1).translate((2, 0, 0)))
    elif name in ("contained-forward", "contained-reverse"):
        solids = (b.Solid.make_box(4, 4, 4), b.Solid.make_box(1, 1, 1).translate((1, 1, 1)))
        if name == "contained-reverse":
            solids = solids[::-1]
    else:
        raise ValueError("Unexpected distance control")
    owners = tuple(b.Compound(children=[shape]) for shape in solids)
    return owners, tuple(owner.solids()[0] for owner in owners)


def numeric(x):
    return type(x) in (int, float) and math.isfinite(x)


def coords(point):
    return [point.X(), point.Y(), point.Z()]


def solid_states(owners, operands):
    if len(owners) != 2 or len(operands) != 2:
        raise ValueError("Expected two independently owned solid operands")
    states = capture_state(owners, operands)
    if len(states) != 2 or any(
            state["root_type"] != SOLID or type(state["solid_count"]) is not int
            or state["solid_count"] != 1
            or any(state[key] is not True for key in ("valid", "closed", "owner_is_same"))
            for state in states):
        raise ValueError("Distance requires the exact closed valid owner-retained solids")
    return states


def observe_distance(owners, operands):
    row = {"before": solid_states(owners, operands)}
    active = ACTIVE.get()
    try:
        extrema = new_extrema()
        extrema.SetMultiThread(False)
        extrema.SetDeflection(1e-7)
        extrema.LoadS1(operands[0].wrapped)
        extrema.LoadS2(operands[1].wrapped)
        row["performed"] = extrema.Perform()
        if row["performed"] is not True:
            raise ValueError("Native distance operation did not perform")
        row["is_done"] = extrema.IsDone()
        if row["is_done"] is not True:
            raise ValueError("Native distance operation did not complete")
        count = row["solution_count"] = extrema.NbSolution()
        if type(count) is not int or not 1 <= count <= 64:
            raise ValueError("Native distance solution count is outside its evidence cap")
        inner = row["inner_solution"] = extrema.InnerSolution()
        value = row["distance_mm"] = extrema.Value()
        if type(inner) is not bool or not numeric(value) or value < 0:
            raise ValueError("Native distance or containment status is invalid")
        points = row["solutions"] = []
        for index in range(1, count + 1):
            first, second = coords(extrema.PointOnShape1(index)), coords(extrema.PointOnShape2(index))
            points.append([first, second])
            if (not all(map(numeric, first + second))
                    or not math.isclose(math.dist(first, second), value, abs_tol=1e-6, rel_tol=0)):
                raise ValueError("Native distance solution points disagree with Value")
    finally:
        try:
            row["after"] = capture_state(owners, operands)
        finally:
            if active is not None:
                active.retain_report(f"{active.arm}-distance.json.gz", row)
    if row["before"] != row["after"]:
        raise ValueError("An operand changed during the native distance observation")
    return row


def observe_common(owners, operands, *, known_empty):
    from experiments import mechanical_r2_interface_corpus as core

    active = ACTIVE.get()
    gnss.check_imports(active.manifest["executing_source_hashes"])
    row = {"original_before": solid_states(owners, operands)}
    placement = {"original_before": core.snapshot(operands)}
    retained = []
    query = {"completed": False}
    brep = None
    local = None
    try:
        local = core.relocate(placement, operands)
        # These real located root solids retain shared topology with the verified originals.
        row["local_before"] = solid_states(local, local)
        query = historical.observe_common(*local, known_empty=known_empty, retained=retained)
        query["completed"] = len(retained) == 1
    except Exception as exc:
        query["operation_error"] = historical.error(exc)
    try:
        row["original_after"] = capture_state(owners, operands)
        if local is not None:
            row["local_after"] = capture_state(local, local)
        query["endpoint_states_unchanged"] = (
            local is not None and "local_before" in row
            and row["original_before"] == row["original_after"]
            and row["local_before"] == row["local_after"]
        )
    except Exception as exc:
        query["endpoint_states_unchanged"] = False
        query["endpoint_error"] = historical.error(exc)
    if len(retained) == 1:
        try:
            brep = core.serialize_result(retained[0])
            active.retain_brep(f"{active.arm}-common.brep", brep)
        except Exception as exc:
            query["brep_error"] = historical.error(exc)
            query["completed"] = False
    query["placement"] = placement
    query["endpoint_states"] = row
    return query, brep


class CompressedBudget:
    def __init__(self, stream, cap):
        self.stream = stream
        self.cap = cap
        self.size = 0

    def write(self, data):
        if self.size + len(data) > self.cap:
            raise ValueError("compressed-byte-limit")
        count = self.stream.write(data)
        self.size += count
        return count


def checked_name(name, suffix):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or not name.endswith(suffix):
        raise ValueError("Unexpected native evidence filename")


def report_chunks(report):
    encoder = json.JSONEncoder(sort_keys=True, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":"))
    for part in encoder.iterencode(historical.safe(report)):
        yield part.encode("utf-8")


def remaining_science_bytes(manifest):
    return COMPRESSED_TOTAL - MANIFEST_RESERVE - sum(manifest["output_sizes"].values())


def verify_existing_state(path, report, receipt):
    actual = hashlib.sha256()
    with gzip.open(path, "rb") as stored:
        for data in report_chunks(report):
            if stored.read(len(data)) != data:
                raise ValueError("Content-addressed native state differs from its saved bytes")
            actual.update(data)
        if stored.read(1) or actual.hexdigest() != receipt["expanded_sha256"]:
            raise ValueError("Content-addressed native state differs from its saved digest")
    with path.open("rb") as stream:
        compressed_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if compressed_digest != receipt["sha256"] or path.stat().st_size != receipt["bytes"]:
        raise ValueError("Content-addressed native state archive differs from its receipt")


def retain_raw_report(out, manifest, name, report, *, max_expanded_bytes=CASE_EXPANDED_MAX):
    checked_name(name, ".json.gz")
    reports = manifest.setdefault("raw_reports", {})
    outputs = manifest.setdefault("outputs", {})
    lengths = manifest.setdefault("output_sizes", {})
    active = ACTIVE.get()
    case = active.arm if active is not None else None
    used_case = sum(entry["expanded_bytes"] for entry in reports.values() if case in entry["cases"])
    used_total = sum(entry["expanded_bytes"] for entry in reports.values())
    state_match = re.fullmatch(r"state-([a-f0-9]{64})\.json\.gz", name)
    if state_match and name in reports:
        receipt = reports[name]
        verify_existing_state(out / name, report, receipt)
        if case not in receipt["cases"]:
            if used_case + receipt["expanded_bytes"] > CASE_EXPANDED_MAX:
                manifest.setdefault("raw_report_failures", {})[name] = {
                    "reason": "expanded-case-byte-limit", "case": case,
                }
                raise ValueError("expanded-case-byte-limit")
            receipt["cases"].append(case)
        return {key: value for key, value in receipt.items() if key != "cases"}
    limit = min(max_expanded_bytes, CASE_EXPANDED_MAX - used_case, EXPANDED_TOTAL - used_total)
    compressed_cap = min(GZIP_MAX, remaining_science_bytes(manifest))
    expanded_hash = hashlib.sha256()
    expanded = 0
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=out, prefix=".raw-", delete=False) as stream:
            temp = Path(stream.name)
            budget = CompressedBudget(stream, compressed_cap)
            with gzip.GzipFile(filename="", mode="wb", fileobj=budget, mtime=0) as packed:
                for data in report_chunks(report):
                    expanded += len(data)
                    if expanded > limit:
                        raise ValueError("expanded-byte-limit")
                    expanded_hash.update(data)
                    packed.write(data)
        with temp.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if state_match and state_match[1] != expanded_hash.hexdigest():
            raise ValueError("Content-addressed native state name differs from canonical SHA-256")
        path = out / name
        os.link(temp, path)
        widths = {"path": name, "bytes": budget.size, "sha256": digest,
                  "expanded_bytes": expanded, "expanded_sha256": expanded_hash.hexdigest()}
        reports[name] = {**widths, "cases": [case]}
        outputs[name] = digest
        lengths[name] = budget.size
        return widths
    except ValueError as exc:
        manifest.setdefault("raw_report_failures", {})[name] = {
            "reason": str(exc), "limit_bytes": limit, "compressed_limit_bytes": compressed_cap,
        }
        raise
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def retain_brep(out, manifest, name, data):
    checked_name(name, ".brep")
    if not isinstance(data, bytes) or not data:
        raise ValueError("Expected actual nonempty native BREP bytes")
    digest = historical.digest(data)
    widths = manifest.setdefault("output_sizes", {})
    outputs = manifest["outputs"]
    path = out / name
    if name in outputs:
        if outputs[name] != digest or path.read_bytes() != data:
            raise ValueError("Native BREP name already has distinct bytes")
    else:
        if len(data) > remaining_science_bytes(manifest):
            raise ValueError("Native BREP exceeds the aggregate science byte cap")
        with path.open("xb") as stream:
            stream.write(data)
        outputs[name] = digest
        widths[name] = len(data)
    return {"path": name, "bytes": len(data), "sha256": digest}


def retain_index(out, manifest, name, value):
    data = (json.dumps(historical.safe(value), indent=2, allow_nan=False) + "\n").encode()
    sizes = manifest["output_sizes"]
    if len(data) > remaining_science_bytes(manifest):
        raise ValueError("PCB8 compact receipt exceeds the science byte cap")
    with (out / name).open("xb") as stream:
        stream.write(data)
    manifest["outputs"][name] = historical.digest(data)
    sizes[name] = len(data)


def require_control(name, distance):
    inner = name != "disjoint"
    expected = 0 if inner else 1
    value = distance.get("distance_mm")
    if (distance.get("inner_solution") is not inner or not numeric(value)
            or not math.isclose(value, expected, abs_tol=1e-7 if inner else 1e-6, rel_tol=0)):
        raise ValueError(f"Native containment distance control failed: {name}")


def require_witnesses(context, arm, report):
    want = context.selected_by_arm[arm]
    probes, bands = report.get("tray_probes", []), report.get("tower_bands", [])
    corner = report.get("screw_contains", {})
    if (report.get("pass") is not True or report.get("arm") != arm
            or report.get("source_sha256") != context.witness_contract_sha256
            or report.get("tier") != context.witness_tier
            or sorted(row["id"] for row in probes) != sorted(want["tray_probes"])
            or sorted(row["z_mm"] for row in bands) != sorted(want["tower_bands_z_mm"])
            or any(row["pass"] is not True for row in [*probes, *bands])
            or corner.get("id") != want["screw_contains"] or corner.get("pass") is not True
            or report.get("external_bearings") != []):
        raise ValueError(f"Registered local witnesses were not established: {arm}")


def valid_empty(row):
    return (row.get("completed") is True and row.get("valid") is True
            and type(row.get("dimension")) is int and row["dimension"] == -1
            and row.get("shape_counts") == EMPTY)


def require_delta(context, report):
    if not isinstance(report, dict):
        raise ValueError("Missing PCB8 native whole-tray proof")
    loss = report.get("loss", {})
    volume = loss.get("volume_mm3")
    if (report.get("pass") is not True or report.get("source_sha256") != context.scope_sha256
            or report.get("tier") != context.delta_tier or report.get("loss_box") != context.loss_box
            or report.get("adverse_matches_frozen") is not True
            or not valid_empty(report.get("nominal_additions", {}))
            or not valid_empty(report.get("loss_outside_box", {}))
            or loss.get("completed") is not True or loss.get("valid") is not True
            or type(loss.get("dimension")) is not int or loss["dimension"] != 3
            or not numeric(volume)
            or not math.isclose(volume, context.expected_loss_mm3,
                                abs_tol=context.delta_tolerance_mm3, rel_tol=0)):
        raise ValueError("PCB8 whole-tray delta did not meet the registered native proof")


def require_query(arm, query, proof):
    raw = query.get("raw", {})
    if (query.get("completed") is not True or raw.get("valid") is not True or proof is None
            or raw.get("fingerprint") != proof["sha256"] or query.get("operands_unchanged") != [True, True]
            or query.get("endpoint_states_unchanged") is False):
        raise ValueError(f"PCB8 Common did not retain a valid immutable native result: {arm}")
    if arm == "nominal":
        if (not valid_empty({"completed": query["completed"], "valid": raw["valid"],
                             "dimension": query.get("raw_dimension"), "shape_counts": raw.get("shape_counts")})
                or query.get("raw_result_type", "").removeprefix("TopAbs_ShapeEnum.") != "TopAbs_COMPOUND"
                or query.get("gross_mm3") is not None or query.get("exceeds_pair_threshold") is not None
                or query.get("errors") != [UNCERTIFIED]):
            raise ValueError("Nominal Common did not complete as a coherent empty result")
    else:
        from experiments import mechanical_r2_pair_local_probe as pair_local

        volume = query.get("gross_mm3")
        if (not pair_local.coherent_raw_observation(query) or query.get("raw_dimension") != 3
                or not numeric(volume) or volume <= historical.PAIR_TOL
                or query.get("exceeds_pair_threshold") is not True):
            raise ValueError("Adverse PCB8 Common did not retain a valid above-threshold positive")


def independent(first, second):
    for original in (*first[0], *first[1]):
        a = getattr(original, "wrapped", original)
        for other in (*second[0], *second[1]):
            b = getattr(other, "wrapped", other)
            if a is b or (hasattr(a, "IsPartner") and a.IsPartner(b)):
                raise ValueError("PCB8 arms reused an owner or native topology")


def check_deadline(context):
    if time.monotonic() >= context.deadline:
        raise ValueError("PCB8 collector exceeded its planned observation window")


def run_arm(context, arm, nominal=None):
    context.arm = arm
    check_deadline(context)
    row = {"arm": arm, "status": "failed", "nominal_clearance_eligible": False}
    try:
        pair = build_pair(context, arm)
        if nominal is not None:
            independent(nominal, pair)
        witnesses = verify_protected_witnesses(context, *pair, arm=arm)
        row["witnesses"] = context.retain_report(f"{arm}-witness-index.json.gz", witnesses)
        require_witnesses(context, arm, witnesses)
        check_deadline(context)
        if arm == "nominal":
            distance = observe_distance(*pair)
            row["distance_mm"] = distance.get("distance_mm")
            if (distance.get("inner_solution") is not False or not numeric(row["distance_mm"])
                    or row["distance_mm"] < .10):
                raise ValueError("Nominal PCB8 numerical separation was not established")
        check_deadline(context)
        query, brep = observe_common(*pair, known_empty=False)
        proof = context.retain_brep(f"{arm}-common.brep", brep) if brep else None
        row["query"] = {key: query[key] for key in ("completed", "gross_mm3", "exceeds_pair_threshold",
                                                   "raw_dimension", "raw_result_type", "errors")
                        if key in query}
        row["raw_common_brep"] = proof
        row["detail"] = context.retain_report(f"{arm}-common-detail.json.gz", query)
        require_query(arm, query, proof)
        check_deadline(context)
        row["nominal_clearance_eligible"] = arm == "nominal"
        row["status"] = "observed"
        return pair
    finally:
        retain_index(context.output_dir, context.manifest, f"{arm}.json", row)


def science_bytes_on_disk(out):
    return sum(path.stat().st_size for path in out.iterdir() if path.is_file())


def finish_manifest(out, manifest):
    """Make only a bounded terminal receipt authoritative."""
    manifest["finished_at"] = controls.timestamp()
    data = bytearray()
    size = 0
    digest = hashlib.sha256()
    for chunk in report_chunks(manifest):
        size += len(chunk)
        digest.update(chunk)
        if size <= MANIFEST_RESERVE:
            data.extend(chunk)
    if size <= MANIFEST_RESERVE and science_bytes_on_disk(out) + size <= COMPRESSED_TOTAL:
        with (out / "manifest.json").open("xb") as stream:
            stream.write(data)
        return manifest["status"] == "diagnostic-completed"

    attempted = {"status": "unfinalized", "expanded_bytes": size,
                 "expanded_sha256": digest.hexdigest()}
    fallback = {
        "schema_version": 1, "mode": MODE, "status": "failed",
        "eligible_final_verdict": False, "stage064_analytic_gate": "failed-not-replaced",
        "head_commit": manifest["head_commit"], "source_commit": manifest["source_commit"],
        "run_id": manifest["run_id"], "started_at": manifest["started_at"],
        "finished_at": manifest["finished_at"],
        "error": "Terminal manifest exceeds its reserved bytes or aggregate science quota",
        "attempted_manifest": attempted,
    }
    # Keep the attempted payload unchanged. Its archive is indexed only by the failed receipt.
    ledger = {key: dict(manifest.get(key, {})) for key in
              ("outputs", "raw_reports", "raw_report_failures")}
    ledger["output_sizes"] = {"previous_artifacts": science_bytes_on_disk(out)}
    if remaining_science_bytes(ledger) > 0:
        try:
            receipt = retain_raw_report(out, ledger, "attempted-manifest.json.gz", manifest)
        except (ValueError, OSError):
            attempted["retention"] = "not retained within the existing evidence budget"
        else:
            attempted.update(receipt)
    else:
        attempted["retention"] = "not retained within the existing evidence budget"
    compact = b"".join(report_chunks(fallback))
    if len(compact) > MANIFEST_RESERVE or science_bytes_on_disk(out) + len(compact) > COMPRESSED_TOTAL:
        raise ValueError("PCB8 failed terminal manifest cannot fit its reserved evidence budget")
    with (out / "manifest.json").open("xb") as stream:
        stream.write(compact)
    return False


def run(out, *, pinset_sha256=None, source_commit=None):
    out.mkdir(exist_ok=False)
    manifest = {**identity(pinset_sha256, source_commit), "schema_version": 1,
                "status": "failed", "outputs": {}, "output_sizes": {}, "unit_order": [],
                "started_at": controls.timestamp()}
    token = None
    try:
        context = verify_inputs(manifest)
        verify_runtime(manifest)
        context.output_dir = out
        context.manifest = manifest
        context.deadline = time.monotonic() + COLLECTOR_SECONDS
        context.retain_brep = lambda name, data: retain_brep(out, manifest, name, data)
        context.retain_report = lambda name, report: retain_raw_report(out, manifest, name, report)
        token = ACTIVE.set(context)
        for name in DISTANCE_CONTROLS:
            context.arm = name
            check_deadline(context)
            manifest["unit_order"].append(name)
            distance = observe_distance(*build_distance_control(name))
            retain_index(out, manifest, f"{name}.json", {
                "distance_mm": distance.get("distance_mm"), "inner_solution": distance.get("inner_solution"),
            })
            require_control(name, distance)
        manifest["unit_order"].append("nominal")
        nominal = run_arm(context, "nominal")
        manifest["unit_order"].append("adverse")
        adverse = run_arm(context, "adverse", nominal)
        context.arm = "whole-tray-delta"
        manifest["unit_order"].append(context.arm)
        check_deadline(context)
        delta = verify_arm_delta(context, nominal, adverse)
        retain_raw_report(out, manifest, "whole-tray-delta-index.json.gz", delta)
        require_delta(context, delta)
        check_deadline(context)
        manifest["status"] = "diagnostic-completed"
    except Exception as exc:
        manifest["error"] = historical.error(exc)
    finally:
        if token is not None:
            ACTIVE.reset(token)
    return 0 if finish_manifest(out, manifest) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--output", type=Path)
    commands.add_argument("--verify-inputs-only", action="store_true")
    parser.add_argument("--pinset-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if args.verify_inputs_only:
        manifest = identity(args.pinset_sha256, args.source_commit)
        try:
            verify_inputs(manifest)
        except Exception as exc:
            manifest.update(status="failed", error=historical.error(exc))
            print(json.dumps(historical.safe(manifest), allow_nan=False))
            return 1
        manifest["status"] = "inputs-verified"
        print(json.dumps(manifest, allow_nan=False))
        return 0
    return run(args.output, pinset_sha256=args.pinset_sha256, source_commit=args.source_commit)


if __name__ == "__main__":
    raise SystemExit(main())
