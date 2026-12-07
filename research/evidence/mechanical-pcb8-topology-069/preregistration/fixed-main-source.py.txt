"""Collect the preregistered retained-band PCB8 topology diagnostic."""
import argparse
from contextvars import ContextVar
from copy import deepcopy
import gzip
import hashlib
from importlib import import_module, metadata
from importlib.util import find_spec
import io
from itertools import combinations
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
MODE = "native-pcb8-topology069-attempt01"
PREREG = "research/evidence/mechanical-pcb8-topology-069/preregistration"
SCOPE = f"{PREREG}/scope.json"
PROTOCOL = f"{PREREG}/protocol-v2.json"
PINSET = f"configs/dispatch/{MODE}-inputs.json"
LOCK = "configs/mechanical-r2/cad-requirements-lock.txt"
MODULE = "experiments.mechanical_r2_pcb8_topology_native_069"
SCOPE_SHA = "da0da2a10386af34c7a4d58a8245c009b68ef7c1591c9b6b983836bebc7b0dde"
PROTOCOL_SHA = "581cee822482c60481e426cbd092fda8f6d11910a0d1eef1789e6749d5003118"
BINDING = ContextVar("topology069_source", default=None)
DEADLINE = ContextVar("topology069_deadline", default=None)
THREADS = ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")
CLIP, ORACLE = "band-0-entire-tray-intersection", "band-0-oracle"
PROFILE = "foot-C20-window"
WHOLE = (138., 141.1)
INTERVALS = ((138., 141.), (141., 141.1))
HEXAGON = ((22., 193.25), (26.1, 193.25), (26.1, 195.65),
           (30., 195.65), (30., 201.25), (22., 201.25))
NORMALS = ((0., -1., 0.), (1., 0., 0.), (0., -1., 0.),
           (1., 0., 0.), (0., 1., 0.), (-1., 0., 0.))
BODY_CALLS = (
    ("parent.clip-minus-oracle", "cut", ("P", "O")),
    ("parent.oracle-minus-clip", "cut", ("O", "P")),
    ("lo.actual", "common", ("P", "Wlo")),
    ("lo.missing", "cut", ("Elo", "Alo")), ("lo.extra", "cut", ("Alo", "Elo")),
    ("hi.actual", "common", ("P", "Whi")),
    ("hi.missing", "cut", ("Ehi", "Ahi")), ("hi.extra", "cut", ("Ahi", "Ehi")),
)
DIRECTIONS = (("L", "R"), ("R", "L"), ("U", "R"), ("R", "U"), ("L", "U"), ("U", "L"))
CONTROLS = {
    "positive_tiled": (((0., 1.), (1., 2.)), (0., 0., 0., 0., 0., 0.), 0.),
    "negative_partial": (((0., 1.),), (0., 0., 0., 2., 2., 0.), 0.),
    "negative_shift": (((.25, 1.25), (1.25, 2.25)), (0., 0., .5, .5, .5, .5), 0.),
    "negative_overlap": (((0., 1.25), (1., 2.)), (0., 0., 0., 0., 0., 0.), .5),
}
VOLUMES = {"P": 169.384, "O": 169.384, "Wlo": 192., "Whi": 6.4,
           "Alo": 163.92, "Ahi": 5.464, "Elo": 163.92, "Ehi": 5.464}
EMPTY = {"TopAbs_COMPOUND": 1}
EPS = 1e-6
MiB = 1024**2


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def receipt(path, body):
    return {"path": path, "bytes": len(body), "sha256": sha(body)}


def bounded_expand(body, limit):
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as stream:
            data = stream.read(limit + 1)
        require(len(data) <= limit, "Expanded report exceeds its fixed limit")
        return data
    except (OSError, EOFError) as exc:
        raise ValueError("Invalid gzip input") from exc


def same_receipt(row, expected):
    return all(row.get(k) == expected[k] for k in ("path", "bytes", "sha256"))


def verify_recorded_pair(zip_path, member_pins, operations):
    require(set(member_pins) == set(operations) == {CLIP, ORACLE}, "Unexpected archive geometry membership")
    records = {}
    used = set()
    try:
        with ZipFile(zip_path) as archive:
            for name in (CLIP, ORACLE):
                selected = {}
                require(set(member_pins[name]) == {"brep", "result"}, "Unexpected archive record types")
                for role in ("brep", "result"):
                    row = member_pins[name][role]
                    member = row["member"]
                    require(isinstance(member, str) and ".." not in member.split("/")
                            and not member.startswith("/") and "\\" not in member
                            and member.rsplit("/", 1)[-1] == row["path"] and member not in used,
                            "Unsafe, duplicate or mismatched archive member")
                    used.add(member)
                    matches = [info for info in archive.infolist() if info.filename == member]
                    require(len(matches) == 1 and not matches[0].is_dir()
                            and 0 < row["bytes"] == matches[0].file_size <= 4 * MiB,
                            "Unexpected archive member size or identity")
                    body = archive.read(matches[0])  # ZipFile validates the member CRC.
                    require(same_receipt(operations[name][role], row)
                            and sha(body) == row["sha256"], "Archive member differs from operation receipt")
                    selected[role] = body
                state_pin = member_pins[name]["result"]
                raw_state = bounded_expand(selected["result"], 32 * MiB)
                require(len(raw_state) == state_pin["expanded_bytes"]
                        and sha(raw_state) == state_pin["expanded_sha256"],
                        "Archived expanded state differs from its receipt")
                state = json.loads(raw_state)
                brep_pin = member_pins[name]["brep"]
                require(same_receipt(state["brep"]["receipt"], brep_pin)
                        and state["brep"]["bytes"] == brep_pin["bytes"]
                        and state["brep"]["sha256"] == state["sha256"] == brep_pin["sha256"],
                        "Archived state does not link to the selected BREP")
                records[name] = {"brep": selected["brep"], "archived_state": state,
                                 "archived_state_bytes": raw_state}
    except (BadZipFile, KeyError, OSError, TypeError, EOFError) as exc:
        raise ValueError("Invalid recorded topology pair archive") from exc
    return records


def checkout(path):
    file = ROOT / path
    require(file.resolve() == file and file.is_file(), f"Unsafe or missing input: {path}")
    return file.read_bytes()


def git(*args):
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
    return subprocess.check_output(("git", *args), cwd=ROOT, env=env)


def verify_inputs():
    binding = BINDING.get()
    require(binding is not None, "Missing reviewed hosted source binding")
    parent, pin_digest = binding
    head = os.environ.get("GITHUB_SHA", "")
    require(os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REF") == f"refs/heads/dispatch/mechanical-r2/{MODE}"
            and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
            and all(re.fullmatch(r"[0-9a-f]{40}", x) for x in (head, parent))
            and re.fullmatch(r"[0-9a-f]{64}", pin_digest), "Invalid hosted source binding")
    require(git("rev-list", "--parents", "-n", "1", "HEAD").decode().split() == [head, parent],
            "Checkout does not match marker and parent")
    marker = f"configs/dispatch/{MODE}-request.json"
    require(git("diff-tree", "--no-commit-id", "--name-status", "-r", head).decode().splitlines()
            == [f"A\t{marker}"], "Unexpected dispatch marker delta")
    request = json.loads(git("cat-file", "blob", f"{head}:{marker}"))
    require(request == {"schema_version": 1, "mode": MODE, "event": "push", "source_commit": parent},
            "Unexpected dispatch request")
    pins_data = checkout(PINSET)
    require(sha(pins_data) == pin_digest and pins_data == git("cat-file", "blob", f"{parent}:{PINSET}"),
            "Pinset differs from the reviewed parent")
    pins = json.loads(pins_data)
    scope_data, protocol_data = checkout(SCOPE), checkout(PROTOCOL)
    require(sha(scope_data) == SCOPE_SHA and sha(protocol_data) == PROTOCOL_SHA,
            "Preregistration differs from the fixed protocol")
    scope = json.loads(scope_data)
    frozen = scope["inputs"]["hashes"]
    current_paths = set(frozen) | {SCOPE, PROTOCOL, LOCK, f"experiments/{Path(__file__).name}",
                                  MODULE.replace(".", "/") + ".py"}
    require(set(pins) == {"schema_version", "mode", "executing_source_hashes"}
            and pins["schema_version"] == 1 and pins["mode"] == MODE
            and set(pins["executing_source_hashes"]) == current_paths, "Unexpected 069 source closure")
    bodies = {}
    for path, expected in pins["executing_source_hashes"].items():
        data = checkout(path)
        require(sha(data) == expected and data == git("cat-file", "blob", f"{parent}:{path}")
                and (path not in frozen or expected == frozen[path]), f"Source identity mismatch: {path}")
        bodies[path] = data
    prior = "research/evidence/mechanical-pcb8-relief-068/attempt01"
    manifest = json.loads(bodies[f"{prior}/manifest.json"])
    index = json.loads(bodies[f"{prior}/result-index.json"])
    detail = json.loads(bounded_expand(bodies[f"{prior}/nominal-protected-material-detail.json.gz"], 32 * MiB))
    archived = scope["inputs"]
    require(manifest["source_commit"] == index["source_commit"] == archived["old_science_source"]
            and manifest["head_commit"] == index["head"] == archived["old_execution_marker"]
            and manifest["run_id"] == index["run_id"] == archived["old_run_id"]
            and manifest["status"] == "failed", "Unexpected archived science origin")
    ops = {}
    files = {item["path"]: item for item in index["files"]}
    for name, selection in archived["member_inputs"].items():
        matches = [row for row in detail["operations"] if row["name"] == name]
        require(len(matches) == 1 and matches[0]["completed"] is True and matches[0]["valid"] is True,
                f"Missing completed source operation: {name}")
        operation = matches[0]
        ops[name] = {"brep": operation["brep"]["receipt"], "result": operation["result"]["receipt"]}
        for row in selection.values():
            path = row["path"]
            require(same_receipt(files[path], row) and manifest["outputs"][path] == row["sha256"],
                    "Selected archive member disagrees with result index")
    records = verify_recorded_pair(ROOT / f"{prior}/provider-stage.zip", archived["member_inputs"], ops)
    records[CLIP]["provenance"] = {
        "mode": MODE, "source_commit": parent, "head_commit": head,
        "pinset_sha256": pin_digest, "executing_source_hashes": pins["executing_source_hashes"],
        "archived_source_hashes": frozen, "historical_run_id": archived["old_run_id"],
        "historical_source_commit": archived["old_science_source"],
        "historical_marker": archived["old_execution_marker"],
        "github_run_id": os.environ.get("GITHUB_RUN_ID"), "scope_sha256": SCOPE_SHA,
        "protocol_sha256": PROTOCOL_SHA,
    }
    return records


def verify_runtime():
    lock = checkout(LOCK)
    pins = dict(line.strip().split("==", 1) for line in lock.decode().splitlines()
                if line.strip() and not line.lstrip().startswith("#"))
    versions = {name: metadata.version(name) for name in pins}
    thread_env = {key: os.environ.get(key) for key in THREADS}
    require(sys.version_info[:3] == (3, 11, 15) and len(pins) == 58 and versions == pins
            and set(thread_env.values()) == {"1"}, "Native runtime differs from reviewed pins")
    return {"python": "3.11.15", "packages": versions, "thread_env": thread_env,
            "lock_sha256": sha(lock), "executable": sys.executable}


def load_native():
    package = MODULE.partition(".")[0]
    expected_package = ROOT / package
    expected = ROOT / (MODULE.replace(".", "/") + ".py")
    namespace = find_spec(package)
    require(namespace is not None and namespace.name == package and namespace.origin is None
            and tuple(namespace.submodule_search_locations or ()) == (str(expected_package),),
            "Unverified native helper namespace")
    spec = find_spec(MODULE)
    require(spec is not None and spec.name == MODULE and spec.origin == str(expected)
            and spec.submodule_search_locations is None and spec.loader is not None
            and expected.resolve() == expected, "Unverified native helper spec origin")
    adapter = import_module(MODULE)
    require(adapter.__name__ == MODULE and adapter.__file__ == str(expected)
            and adapter.__spec__ is not None and adapter.__spec__.origin == str(expected),
            "Loaded native helper differs from verified origin")
    return adapter


def check_deadline():
    limit = DEADLINE.get()
    require(limit is None or time.monotonic() < limit, "Collector observation deadline exceeded")


class EvidenceStore:
    def __init__(self, out, *, stored_limit=8 * MiB, terminal_reserve=128 * 1024,
                 expanded_case_limit=32 * MiB, expanded_total_limit=96 * MiB):
        self.out = out
        self.stored_limit = stored_limit
        self.reserve = terminal_reserve
        self.expanded_case_limit = expanded_case_limit
        self.expanded_total_limit = expanded_total_limit
        self.files = {}
        self.case_reports = {}
        self.expanded = {}
        self.stored_bytes = 0

    def retain_bytes(self, name, body):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name)
                and name != "manifest.json" and isinstance(body, bytes), "Invalid evidence payload")
        row = receipt(name, body)
        if name in self.files:
            require(self.files[name] == row and (self.out / name).read_bytes() == body,
                    "Conflicting evidence payload")
            return row
        require(self.stored_bytes + len(body) <= self.stored_limit - self.reserve,
                "Evidence exceeds physical byte limit")
        with (self.out / name).open("xb") as stream:
            stream.write(body)
        self.files[name] = row
        self.stored_bytes += len(body)
        return row

    def retain_report(self, name, payload, *, case):
        data = json_bytes(payload)
        case_names = self.case_reports.setdefault(case, set())
        require(sum(self.expanded[n] for n in case_names | {name} if n != name)
                + len(data) <= self.expanded_case_limit, "Expanded evidence exceeds case budget")
        require(sum(n for k, n in self.expanded.items() if k != name) + len(data) <= self.expanded_total_limit,
                "Expanded evidence exceeds total budget")
        body = gzip.compress(data, mtime=0)
        require(len(body) <= 4 * MiB, "Evidence gzip exceeds per-file budget")
        row = self.retain_bytes(name, body)
        case_names.add(name)
        self.expanded[name] = len(data)
        return {**row, "expanded_bytes": len(data), "expanded_sha256": sha(data)}

    def finish(self, manifest):
        attempt = json_bytes({**manifest, "files": self.files})
        success = manifest["status"] == "diagnostic-completed"
        if len(attempt) > self.reserve:
            success = False
            failure = {"status": "failed", "eligible_final_verdict": False,
                       "error": "Terminal evidence exceeds reserve",
                       "attempted_bytes": len(attempt), "attempted_sha256": sha(attempt)}
            try:
                held = self.retain_report("attempted-manifest.json.gz", json.loads(attempt), case="terminal")
                extended = {**failure, "attempted_manifest": held}
                if len(json_bytes(extended)) <= self.reserve:
                    failure = extended
            except ValueError:
                pass
            attempt = json_bytes(failure)
            if len(attempt) > self.reserve:
                attempt = json_bytes({"status": "failed", "attempted_bytes": failure["attempted_bytes"],
                                      "attempted_sha256": failure["attempted_sha256"]})
        require(len(attempt) <= self.reserve and self.stored_bytes + len(attempt) <= self.stored_limit,
                "Terminal record exceeds fixed capacity")
        with (self.out / "manifest.json").open("xb") as stream:
            stream.write(attempt)
        return success


def evidence_value(value, store):
    """Keep measured bytes as exact disk receipts. Live handles never enter JSON."""
    if isinstance(value, bytes):
        return store.retain_bytes(f"raw-{sha(value)}.brep", value)
    if isinstance(value, dict):
        return {k: evidence_value(v, store) for k, v in value.items() if k != "handle"}
    if isinstance(value, (list, tuple)):
        return [evidence_value(v, store) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    return value


def numeric(value):
    return type(value) in (float, int) and math.isfinite(value)


def strict_properties(old, new):
    try:
        a, b = old["properties"], new["properties"]
        tensors = (a["central_inertia_mm5"], b["central_inertia_mm5"])
        if not all(len(t) == 3 and all(len(v) == 3 for v in t) for t in tensors):
            return False
        x, y = ([z for row in t for z in row] for t in tensors)
        if not all(numeric(z) for z in (*x, *y, a["volume_mm3"], b["volume_mm3"])):
            return False
        com_a, com_b = a["com_mm"], b["com_mm"]
        bounds_a, bounds_b = a["bounds_mm"], b["bounds_mm"]
        return (len(com_a) == len(com_b) == 3 and len(bounds_a) == len(bounds_b) == 2
                and all(len(f) == 3 for f in (*bounds_a, *bounds_b))
                and math.dist(com_a, com_b) < 1e-4
                and all(math.dist(c, d) < .002 for c, d in zip(bounds_a, bounds_b))
                and min(a["volume_mm3"], b["volume_mm3"]) > 0.
                and math.isclose(a["volume_mm3"], b["volume_mm3"], abs_tol=EPS, rel_tol=2e-6)
                and math.dist(x, y) <= 1e-7 + 1e-9 * math.hypot(*x))
    except (KeyError, TypeError, ValueError):
        return False


def consistent_orientation(state):
    placement = state.get("placement")
    if not isinstance(placement, dict):
        return False
    native = placement.get("orientation")
    normalized = state.get("orientation", native)
    return (isinstance(native, str) and isinstance(normalized, str)
            and native.rsplit(".", 1)[-1] == normalized.rsplit(".", 1)[-1])


def observation_valid(state):
    return (isinstance(state, dict) and state.get("observation_stable") is True
            and state.get("error") is None)


def valid_endpoint(endpoint):
    return (isinstance(endpoint, dict) and observation_valid(endpoint.get("state"))
            and isinstance(endpoint.get("brep"), bytes) and bool(endpoint["brep"])
            and endpoint.get("error") is None
            and ("valid" not in endpoint["state"] or endpoint["state"]["valid"] is True))


def compare_readback(archived_state, observed_state, input_bytes, output_bytes):
    fields = ("root_type", "placement", "free", "valid", "closed",
              "solid_count", "shells_closed", "shape_counts", "flags")
    props = strict_properties(archived_state, observed_state)
    changed = [key for key in fields if key not in archived_state or key not in observed_state
               or archived_state[key] != observed_state[key]]
    if not all(consistent_orientation(row) for row in (archived_state, observed_state)):
        changed.append("orientation")
    if not observation_valid(observed_state):
        changed.append("observation_status")
    if input_bytes != output_bytes or not input_bytes:
        changed.append("serialized_bytes")
    root = (archived_state.get("root_type") == "TopAbs_COMPOUND"
            and archived_state.get("solid_count") == 1
            and archived_state.get("shells_closed") == [True]
            and archived_state.get("closed") is True and archived_state.get("valid") is True)
    return {"strict_properties": props, "historically_comparable": bool(root and props and not changed),
            "changed": changed}


def area_close(actual, expected):
    return numeric(actual) and abs(actual - expected) * 3.1 <= EPS


def raw_result(row):
    return (isinstance(row, dict) and row.get("completed") is True and row.get("valid") is True
            and isinstance(row.get("brep"), bytes) and bool(row["brep"])
            and row.get("error") is None
            and ("state" not in row or observation_valid(row["state"]))
            and ("fingerprint" not in row or row["fingerprint"] == sha(row["brep"])))


def empty_result(row):
    return (raw_result(row) and row.get("dimension") == -1 and row.get("shape_counts") == EMPTY
            and row.get("area_mm2") in (None, 0) and row.get("volume_mm3") in (None, 0))


def residual_area(row):
    if empty_result(row):
        return 0.
    if raw_result(row) and row.get("dimension") == 2:
        counts = row.get("shape_counts")
        if not isinstance(counts, dict):
            return None
        area = row.get("area_mm2")
        if (counts.get("TopAbs_FACE", 0) > 0 and not ({"TopAbs_SOLID", "TopAbs_SHELL"} & counts.keys())
                and numeric(area) and area > 0.):
            return area
    return None


def overlap_area(row):
    if raw_result(row) and row.get("dimension") in (0, 1) and row.get("area_mm2") == 0:
        counts = row.get("shape_counts")
        if isinstance(counts, dict) and not ({"TopAbs_FACE", "TopAbs_SHELL", "TopAbs_SOLID"} & counts.keys()):
            expected = "TopAbs_VERTEX" if row["dimension"] == 0 else "TopAbs_EDGE"
            if counts.get(expected, 0) > 0:
                return 0.
    return residual_area(row)


def validate_cap(row, z, sign):
    plane = row.get("plane_z_mm")
    require(row.get("valid") is True and row.get("surface_type") == "GeomAbs_Plane"
            and tuple(row.get("outward_normal", ())) == (0., 0., sign)
            and numeric(plane) and abs(plane - z) <= EPS
            and numeric(row.get("area_mm2")) and row["area_mm2"] > 0.
            and not row.get("inner_loops_xyz_mm"), "Invalid planar cap ticket")
    loop = row.get("outer_loop_xyz_mm", ())
    require(all(len(p) == 3 and all(numeric(x) for x in p) and abs(p[2] - z) <= EPS for p in loop),
            "Cap trim is outside its fixed plane")


def same_shape(adapter, a, b):
    return a is b or adapter.is_same(a, b) is True


def valid_control_face(row, span):
    a, b = span
    loop = {tuple(point) for point in row["outer_loop_xyz_mm"]}
    bounds = row["bounds_mm"]
    return (len(row["outer_loop_xyz_mm"]) == 4
            and loop == {(x, y, 141.) for x in span for y in (0., 2.)}
            and list(map(tuple, bounds)) == [(a, 0., 141.), (b, 2., 141.)]
            and area_close(row["area_mm2"], (b - a) * 2.))


def validate_cap_members(label, sets, adapter):
    require(set(sets) == {"L", "U", "R"} and all(sets.values()), "Incomplete cap membership")
    rows = [row for group in sets.values() for row in group]
    for a, b in combinations(rows, 2):
        require(a["id"] != b["id"] and a["identity"] != b["identity"]
                and not same_shape(adapter, a["handle"], b["handle"]), "Aliased cap faces")
    for key, group in sets.items():
        for row in group:
            validate_cap(row, 141., -1. if key == "U" else 1.)
        if label != "actual":
            spans = CONTROLS[label][0] if key == "U" else ((0., 2.),)
            require(len(group) == len(spans) and all(
                valid_control_face(row, span) for row, span in zip(group, spans)),
                "Wrong native control geometry")


def take_snapshot(adapter, handle):
    state, brep = adapter.snapshot(handle)
    require(isinstance(state, dict) and isinstance(brep, bytes) and bool(brep),
            "Missing native endpoint state")
    return {"state": state, "brep": brep}


def face_query(adapter, retain, id_, method, source, targets):
    check_deadline()
    faces = (source, *targets)
    before, after, row, error = [], [], None, None
    try:
        for face in faces:
            before.append(take_snapshot(adapter, face["handle"]))
        require(all(map(valid_endpoint, before)), "Invalid starting native face snapshot")
        if method == "cut":
            row = adapter.cut_faces(source["handle"], tuple(x["handle"] for x in targets))
        else:
            row = adapter.common_faces(source["handle"], targets[0]["handle"])
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    try:
        for face in faces:
            after.append(take_snapshot(adapter, face["handle"]))
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    retain({"id": id_, "method": method, "args": [f["id"] for f in faces],
            "before": before, "after": after, "result": row, "error": error})
    return row if error is None and before == after and all(map(valid_endpoint, after)) else None


def observe_cap_sets(label, sets, adapter, retain):
    validate_cap_members(label, sets, adapter)
    differences = []
    for source, target in DIRECTIONS:
        areas = []
        for index, member in enumerate(sets[source]):
            row = face_query(adapter, retain, f"{label}.{source}-{target}.{index}", "cut",
                             member, sets[target])
            areas.append(residual_area(row))
        differences.append(None if None in areas else sum(areas))
    overlaps = []
    for group, members in sets.items():
        for index, (a, b) in enumerate(combinations(members, 2)):
            row = face_query(adapter, retain, f"{label}.{group}.overlap.{index}", "common", a, [b])
            overlaps.append(overlap_area(row))
    totals = {k: sum(row["area_mm2"] for row in v) for k, v in sets.items()}
    target = 54.64 if label == "actual" else 4.
    equality = all(v == 0. for v in differences + overlaps) and all(
        area_close(a, target) for a in totals.values())
    qualified = False
    if label in CONTROLS:
        spans, expected_diff, expected_overlap = CONTROLS[label]
        qualified = (all((v == 0. if e == 0. else numeric(v) and v > 0. and area_close(v, e))
                         for v, e in zip(differences, expected_diff))
                     and (overlaps == [] if len(spans) == 1 else
                          len(overlaps) == 1 and
                          (overlaps[0] == 0. if expected_overlap == 0. else
                           numeric(overlaps[0]) and overlaps[0] > 0.
                           and area_close(overlaps[0], expected_overlap)))
                     and area_close(totals["U"], sum(2. * (b - a) for a, b in spans)))
    return {"sets_equal_and_disjoint": equality, "control_qualified": qualified,
            "directed_area_mm2": differences, "overlap_area_mm2": overlaps, "set_areas_mm2": totals}


def support(row):
    a, b = row["bounds_mm"]
    n = tuple(row["outward_normal"])
    offset = row["plane_offset_mm"]
    require(numeric(offset), "Missing world plane offset")
    matches = []
    for i, outward in enumerate(NORMALS):
        if n != outward:
            continue
        p, q = HEXAGON[i], HEXAGON[(i + 1) % len(HEXAGON)]
        fixed = 0 if outward[0] else 1
        moving = 1 - fixed
        lo, hi = sorted((p[moving], q[moving]))
        if (abs(offset - p[fixed] * outward[fixed]) <= EPS
                and lo - EPS <= a[moving] < b[moving] <= hi + EPS
                and all(abs(point[fixed] - p[fixed]) <= EPS for point in (a, b))):
            matches.append(i)
    require(len(matches) == 1, "Unregistered planar L-wall support")
    return matches[0]


def validate_census(census, interval, role, *, seam=False, state=None, qualify_seam=True):
    require(census["owner"] == role and not census.get("errors"), "Incomplete owner census")
    if "before" in census or "after" in census:
        require(valid_endpoint(census.get("before")) and valid_endpoint(census.get("after"))
                and census["before"] == census["after"], "Census has invalid or changed endpoint state")
    vertices, edges, faces = (census[k] for k in ("vertices", "edges", "faces"))
    require(vertices and edges and faces, "Incomplete native occurrence census")
    lo, hi = interval
    caps = {"bottom": [], "top": []}
    uses = {edge: [] for edge in edges}
    own_vertices = set()
    face_ids = set()
    face_supports = {}
    for row in faces:
        key = row["id"]
        require(key not in face_ids and row.get("owner") == role and row["path"][0] == role
                and row.get("valid") is True and row["surface_type"] == "GeomAbs_Plane"
                and not row.get("inner_loops_xyz_mm"), "Invalid or aliased owned face")
        face_ids.add(key)
        for vertex in row["vertex_ids"]:
            require(vertex in vertices, "Unbound face vertex")
            own_vertices.add(vertex)
        boundary = row["edge_uses"]
        ids = row["vertex_ids"]
        require(len(ids) >= 3 and len(ids) == len(boundary), "Incomplete face boundary")
        for (a, b), use in zip(zip(ids, (*ids[1:], ids[0])), boundary):
            edge = edges[use["edge"]]
            endpoints = edge["endpoints"]
            require(([a, b] == endpoints and use["direction"] == 1)
                    or ([b, a] == endpoints and use["direction"] == -1),
                    "Coedge does not resolve to its native endpoint group")
            uses[use["edge"]].append((row, use["direction"]))
        z0, z1 = row["z_span_mm"]
        require(row["outer_loop_xyz_mm"] == [vertices[v] for v in ids],
                "Face trim does not resolve to owned vertices")
        actual_z = [vertices[v][2] for v in ids]
        require(abs(z0 - min(actual_z)) <= EPS and abs(z1 - max(actual_z)) <= EPS,
                "Face Z span disagrees with its trimmed vertices")
        normal = tuple(row["outward_normal"])
        if normal in ((0., 0., -1.), (0., 0., 1.)):
            side = "top" if normal[2] == 1. else "bottom"
            validate_cap(row, hi if side == "top" else lo, normal[2])
            caps[side].append(row)
        else:
            face_supports[key] = support(row)
    require(own_vertices == set(vertices) and all(len(u) == 2 and u[0][1] == -u[1][1] for u in uses.values()),
            "Census has missing or unpaired native coedges")
    if state is not None:
        counts = state["shape_counts"]
        require(counts["TopAbs_FACE"] == len(faces) and counts["TopAbs_WIRE"] == len(faces)
                and counts["TopAbs_EDGE"] == sum(map(len, uses.values()))
                and counts["TopAbs_VERTEX"] == 2 * sum(map(len, uses.values())),
                "Census occurrence counts disagree with restored state")
    require(set(face_supports.values()) == set(range(6)) and all(caps.values()),
            "Incomplete cap or wall membership")
    internal = set()
    for k, xyz in vertices.items():
        require(len(xyz) == 3 and all(numeric(x) for x in xyz), "Invalid native vertex XYZ")
        if min(abs(xyz[2] - lo), abs(xyz[2] - hi)) > EPS:
            require(seam and abs(xyz[2] - 141.) <= EPS, "Unexpected native axial event")
            internal.add(k)
    matched = set()
    if seam and qualify_seam:
        for key, group in uses.items():
            edge = edges[key]
            a, b = edge["endpoints"]
            if not {a, b} <= internal:
                continue
            (first, _), (second, _) = group
            sides = [face_supports.get(row["id"]) for row in (first, second)]
            spans = sorted((first["z_span_mm"], second["z_span_mm"]))
            if (first["id"] != second["id"] and sides[0] is not None and sides[0] == sides[1]
                    and edge["curve_type"] == "GeomAbs_Line" and numeric(edge["length_mm"])
                    and edge["length_mm"] > 0. and spans[0][0] < 141. - EPS
                    and abs(spans[0][1] - 141.) <= EPS and abs(spans[1][0] - 141.) <= EPS
                    and spans[1][1] > 141. + EPS
                    and abs(first["plane_offset_mm"] - second["plane_offset_mm"]) <= EPS):
                matched.update((a, b))
        require(internal and matched == internal, "Unqualified or ambiguous retained seam incidence")
    return caps


def classify_censuses(censuses):
    validate_census(censuses[CLIP], WHOLE, "P", seam=True)
    validate_census(censuses[ORACLE], WHOLE, "O")
    return {"retained_support_subdivision": True, "historical_first_vertex_xyz_mm": None,
            "historical_boolean_ancestry": None}


def keep_event(store, row, case):
    rendered = evidence_value(row, store)
    filename = f"{row['id']}.json.gz"
    meta = store.retain_report(filename, rendered, case=case)
    raw = rendered.get("result")
    return {"id": row["id"], "metadata": meta,
            "result_brep": raw.get("brep") if isinstance(raw, dict) else None}


def require_volume(state, expected, interval):
    props = state["properties"]
    bounds = props["bounds_mm"]
    com = props["com_mm"]
    volume = props["volume_mm3"]
    require(state.get("valid") is True and state.get("closed") is True
            and state["solid_count"] == 1 and state["shells_closed"] == [True]
            and numeric(volume) and volume > 1e-7 and abs(volume - expected) <= EPS
            and all(numeric(x) for x in com) and len(com) == 3
            and len(bounds) == 2 and all(len(p) == 3 and all(numeric(x) for x in p) for p in bounds)
            and all(a <= p <= b for a, p, b in zip(bounds[0], com, bounds[1]))
            and all(abs(z - point[2]) < .002 for z, point in zip(interval, bounds))
            and all(abs(x - p[0]) < .002 and abs(y - p[1]) < .002
                    for x, y, p in zip((22., 30.), (193.25, 201.25), bounds)),
            "Native solid properties disagree with the selected interval")


def census_metadata(value):
    if isinstance(value, dict):
        return {key: census_metadata(item) for key, item in value.items() if key != "handle"}
    if isinstance(value, (list, tuple)):
        return [census_metadata(item) for item in value]
    return value


def same_census(native, current, recorded):
    return (census_metadata(current) == census_metadata(recorded)
            and all(same_shape(native, a["handle"], b["handle"])
                    for a, b in zip(current["faces"], recorded["faces"])))


def ticket_intervals(role):
    if role in ("P", "O"):
        return WHOLE
    return INTERVALS[0] if role.endswith("lo") else INTERVALS[1]


def validate_body_geometry(bundle, parents, native, restored, source_states, events, receipts):
    require(bundle["profile"] == PROFILE and tuple(map(tuple, bundle["intervals"])) == INTERVALS,
            "Unexpected topology geometry profile or leaves")
    tickets = bundle["tickets"]
    require(set(tickets) == set(VOLUMES), "Unexpected body ticket membership")
    source_roles = {"P": CLIP, "O": ORACLE, "Wlo": "window", "Whi": "window",
                    "Elo": "hexagon-extrusion", "Ehi": "hexagon-extrusion",
                    "Alo": "lo.actual", "Ahi": "hi.actual"}
    for role, ticket in tickets.items():
        handle = ticket["handle"]
        owner_name = CLIP if role == "P" else ORACLE if role == "O" else role
        before = {"state": ticket["state"], "brep": ticket["brep"]}
        require(ticket["role"] == role and ticket["path"][0] == role
                and ticket["owner"] == owner_name and ticket["source"] == source_roles[role]
                and tuple(ticket["interval"]) == ticket_intervals(role)
                and isinstance(ticket["brep"], bytes) and sha(ticket["brep"]) == ticket["brep_sha256"]
                and valid_endpoint(before)
                and take_snapshot(native, handle) == before, "Invalid native owner or body ticket")
        if role in ("P", "O"):
            name = source_roles[role]
            require(same_shape(native, restored[name], handle) and before == source_states[name],
                    "Body bundle replaced an archived operand")
        if role.startswith("E"):
            require(tuple(map(tuple, ticket["profile_xy_mm"])) == HEXAGON,
                    "Leaf oracle does not use the frozen polygon")
        require_volume(ticket["state"], VOLUMES[role], ticket_intervals(role))
    for a, b in combinations(tickets.values(), 2):
        require(a["identity"] != b["identity"]
                and not same_shape(native, a["handle"], b["handle"]), "Aliased native body roles")
    require(bundle["body_events"] == receipts and len(events) == len(BODY_CALLS),
            "Missing or unexpected body operation receipts")
    for row, expected in zip(events, BODY_CALLS):
        id_, method, args = expected
        require((row["id"], row["method"], tuple(row["args"])) == expected and not row.get("error"),
                "Body operation roster or argument order disagrees")
        before = [{"state": tickets[k]["state"], "brep": tickets[k]["brep"]} for k in args]
        require(row["before"] == row["after"] == before and all(map(valid_endpoint, row["before"])),
                "Body operation has invalid or changed endpoint state")
        raw = row["result"]
        require(raw_result(raw) and raw.get("fingerprint") == sha(raw["brep"]),
                f"Invalid native body result: {id_}")
        if method == "cut":
            require(empty_result(raw), f"Body difference was not empty: {id_}")
        else:
            target = tickets["Alo" if id_.startswith("lo") else "Ahi"]
            measured = raw.get("volume_mm3")
            require(raw.get("closed") is True and raw.get("dimension") == 3
                    and raw.get("shape_counts") == target["state"]["shape_counts"]
                    and raw["brep"] == target["brep"] and numeric(measured) and measured > 1e-7
                    and abs(measured - target["state"]["properties"]["volume_mm3"]) <= EPS,
                    "Actual leaf intersection did not return the retained native leaf")
    censuses = bundle["censuses"]
    require(set(censuses) == {"P", "O", "Alo", "Ahi"}
            and same_census(native, censuses["P"], parents[CLIP])
            and same_census(native, censuses["O"], parents[ORACLE]),
            "Body bundle replaced a durable parent census")
    derived = {}
    for role, census in censuses.items():
        before = {"state": tickets[role]["state"], "brep": tickets[role]["brep"]}
        if "before" in census:
            require(census["before"] == before, "Body census belongs to another native operand")
        for row in census["faces"]:
            require(native.owns_occurrence(tickets[role]["handle"], row["handle"]) is True,
                    "Face ticket does not resolve to its actual native owner")
        for side, rows in validate_census(census, ticket_intervals(role), role, seam=role == "P",
                                          state=tickets[role]["state"]).items():
            if role != "O":
                derived[f"{role}.{side}"] = rows
    require(bundle["caps"] == derived, "Cap membership differs from complete owner census")
    reference = bundle["reference"]
    validate_cap(reference, 141., 1.)
    require(reference["owner"] == "R" and reference["path"][0] == "R"
            and reference["source"] == "independent-frozen-hexagon"
            and len(reference["outer_loop_xyz_mm"]) == len(HEXAGON)
            and {tuple(row[:2]) for row in reference["outer_loop_xyz_mm"]} == set(HEXAGON),
            "Transition reference does not match the independent L")
    transition = {"L": derived["Alo.top"], "U": derived["Ahi.bottom"], "R": [reference]}
    require(bundle["transition"] == transition, "Actual transition omits or replaces registered caps")
    return derived, transition


def check_other_caps(caps, adapter, keep):
    shared = {"Alo.top", "Ahi.bottom"}
    for label, rows in caps.items():
        require(area_close(sum(row["area_mm2"] for row in rows), 54.64),
                f"Incorrect measured complete cap area: {label}")
        if label in shared:
            continue
        for i, (a, b) in enumerate(combinations(rows, 2)):
            require(a["identity"] != b["identity"] and not same_shape(adapter, a["handle"], b["handle"]),
                    "Aliased tiles in owned cap")
            raw = face_query(adapter, keep, f"{label}.overlap.{i}", "common", a, [b])
            require(overlap_area(raw) == 0., "Nonzero or unqualified cap tile intersection")


def run(out):
    out.mkdir()
    store = EvidenceStore(out)
    manifest = {"mode": MODE, "status": "failed", "eligible_final_verdict": False,
                "continuity_qualified": False, "historical_first_vertex_xyz_mm": None,
                "historical_boolean_ancestry": None, "historical_interpretation": "inconclusive",
                "qualified_controls": [], "body_operations": []}
    token = DEADLINE.set(time.monotonic() + 240)
    try:
        records = verify_inputs()
        if "provenance" in records[CLIP]:
            manifest["provenance"] = records[CLIP]["provenance"]
        manifest["runtime"] = verify_runtime()
        check_deadline()
        adapter = load_native()
        restored, observed, parents, proof, census_states = {}, {}, {}, {}, {}
        for name in (CLIP, ORACLE):
            raw = records[name]["brep"]
            store.retain_bytes(f"{name}-original.brep", raw)
            store.retain_bytes(f"{name}-archived-state.json", records[name].get(
                "archived_state_bytes", json_bytes(records[name]["archived_state"])))
            handle = restored[name] = adapter.decode(raw)
            baseline = observed[name] = take_snapshot(adapter, handle)
            proof[name] = compare_readback(records[name]["archived_state"], baseline["state"],
                                           raw, baseline["brep"])
            store.retain_report(f"{name}-readback.json.gz", evidence_value(
                {"proof": proof[name], "readback": baseline}, store), case=name)
            if valid_endpoint(baseline):
                census = parents[name] = adapter.census(handle)
                store.retain_report(f"{name}-census.json.gz", evidence_value(census, store), case=name)
                after = census_states[name] = take_snapshot(adapter, handle)
                if after != baseline or not valid_endpoint(after):
                    store.retain_report(f"{name}-post-census.json.gz",
                                        evidence_value(after, store), case=name)
            check_deadline()
        manifest["readback"] = proof
        require(all(row["historically_comparable"] for row in proof.values()),
                "Archived comparison is inconclusive")
        for name, role in ((CLIP, "P"), (ORACLE, "O")):
            baseline, census = observed[name], parents[name]
            require(census_states[name] == baseline and valid_endpoint(census_states[name]),
                    "Parent census has invalid or changed restored operand")
            if "before" in census:
                require(census["before"] == baseline, "Parent census does not bind to restored operand")
            validate_census(census, WHOLE, role, seam=name == CLIP, state=baseline["state"],
                            qualify_seam=False)
            for face in census["faces"]:
                require(adapter.owns_occurrence(restored[name], face["handle"]) is True,
                        "Parent face lacks verified native ownership")
        classification = classify_censuses(parents)
        events = []
        receipts = manifest["body_operations"]

        def emit(row):
            earned = keep_event(store, row, row["id"].split(".", 1)[0])
            # Only serialized metadata enters the manifest, and the stored state is immutable.
            events.append(deepcopy(row))
            receipts.append(deepcopy(earned))
            check_deadline()
            return earned

        bundle = adapter.build_leaves(restored[CLIP], restored[ORACLE], PROFILE, INTERVALS, emit=emit)
        serial_bundle = {k: v for k, v in bundle.items() if k != "body_events"}
        store.retain_report("geometry-bundle.json.gz", evidence_value(serial_bundle, store), case="geometry")
        caps, transition = validate_body_geometry(bundle, parents, adapter, restored, observed, events, receipts)
        controls = adapter.build_face_controls()
        store.retain_report("face-control-inputs.json.gz", evidence_value(controls, store), case="controls")
        require(set(controls) == set(CONTROLS), "Incomplete registered native face controls")
        for label in CONTROLS:
            def keep_control(row):
                return keep_event(store, row, label)
            proof = observe_cap_sets(label, controls[label], adapter, keep_control)
            require(proof["control_qualified"], f"Native face control did not qualify: {label}")
            manifest["qualified_controls"].append(label)
        def keep_actual(row):
            return keep_event(store, row, "transition")
        check_other_caps(caps, adapter, keep_actual)
        manifest["transition"] = observe_cap_sets("actual", transition, adapter, keep_actual)
        require(manifest["transition"]["sets_equal_and_disjoint"], "Actual cap coverage is unqualified")
        check_deadline()
        manifest.update(status="diagnostic-completed", continuity_qualified=True,
                        classification=classification, historical_interpretation="retained-support-subdivision")
    except Exception as exc:
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        if getattr(exc, "evidence", None) is not None:
            try:
                manifest["partial_native_evidence"] = store.retain_report(
                    "partial-native-evidence.json.gz", evidence_value(exc.evidence, store), case="partial")
            except (TypeError, ValueError) as retention_error:
                manifest["partial_native_retention_error"] = str(retention_error)
    finally:
        DEADLINE.reset(token)
    return 0 if store.finish(manifest) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--output", type=Path)
    commands.add_argument("--verify-inputs-only", action="store_true")
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--pinset-sha256", required=True)
    args = parser.parse_args()
    token = BINDING.set((args.source_commit, args.pinset_sha256))
    try:
        if args.verify_inputs_only:
            summary = {"mode": MODE, "source_commit": args.source_commit,
                       "head_commit": os.environ.get("GITHUB_SHA"), "pinset_sha256": args.pinset_sha256,
                       "eligible_final_verdict": False}
            try:
                records = verify_inputs()
                summary.update(records[CLIP]["provenance"], status="inputs-verified",
                               member_hashes={k: sha(r["brep"]) for k, r in records.items()})
            except Exception as exc:
                print(json.dumps({**summary, "status": "failed", "error": str(exc)}))
                return 1
            print(json.dumps(summary))
            return 0
        return run(args.output)
    finally:
        BINDING.reset(token)


if __name__ == "__main__":
    raise SystemExit(main())
