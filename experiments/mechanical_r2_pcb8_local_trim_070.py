"""Collect the versioned 070 retained planar-trim diagnostic."""
import argparse
from contextvars import ContextVar
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
from importlib import metadata
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
import time
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
MODE = "native-pcb8-local-trim070-attempt01"
NATIVE = "experiments.mechanical_r2_pcb8_local_trim_native_070"
BASE = "research/evidence/mechanical-pcb8-local-trim-070/preregistration"
SCOPE = f"{BASE}/scope-v3.json"
PROTOCOL = f"{BASE}/protocol-v3.json"
SCOPE_SHA = "274939c4a4f21d539bc1535f836643e99a3146de5bcb83ae156c51eb28deb4fa"
PROTOCOL_SHA = "6b3d14f08cb35c31948ddadfce1f9c3b04c2cbbf7edca6131d91804209b1cc40"
PINSET = f"configs/dispatch/{MODE}-inputs.json"
LOCK = "configs/mechanical-r2/cad-requirements-lock.txt"
CONTROL_NAMES = ("stepped", "notch", "overlap", "off-plane", "reversed")
TARGET_NAMES = ("E5", "E6")
CLASSIFIER = dict(uv_tol=1e-7, use_bbox=False, gap_check_tol=.1)
THREADS = ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")
BINDING = ContextVar("local_trim070_source", default=None)
DEADLINE = ContextVar("local_trim070_deadline", default=None)
MiB = 1024**2
Z = Fraction(141)
H = Fraction.from_float(.05)
EPS = Fraction.from_float(1e-6)
UV_TOL = Fraction.from_float(1e-7)
SYNTHETIC_BOUNDS = tuple(map(Fraction.from_float, (193.25, 194.25)))
TARGETS = {
    "E5": (1, SYNTHETIC_BOUNDS, "P/face/0.0.5", "P/face/0.0.0", "P/TopAbs_EDGE/5"),
    "E6": (0, tuple(map(Fraction.from_float, (22., 26.1))), "P/face/0.0.6", "P/face/0.0.1", "P/TopAbs_EDGE/6"),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def deadline():
    stop = DEADLINE.get()
    require(stop is None or time.monotonic() < stop, "070 collector observation deadline exceeded")


def number(value):
    require(type(value) in (int, float) and math.isfinite(value), "Missing/nonfinite native number")
    return Fraction.from_float(float(value))


def scalar(value):
    f = float(value)
    require(math.isfinite(f), "Nonfinite binary64")
    return {"bits": struct.pack(">d", f).hex(), "hex": f.hex(), "ratio": list(f.as_integer_ratio())}


def binary(record):
    require(isinstance(record, dict) and isinstance(record.get("bits"), str)
            and re.fullmatch(r"[0-9a-f]{16}", record["bits"]), "Incomplete native binary64 record")
    f = struct.unpack(">d", bytes.fromhex(record["bits"]))[0]
    require(math.isfinite(f) and scalar(f) == record, "Inconsistent or nonfinite native binary64 evidence")
    return number(f)


def vector(record, dimension):
    require(isinstance(record, (tuple, list)) and len(record) == dimension, "Unexpected native vector size")
    return tuple(binary(x) for x in record)


def rounded(vector_):
    return tuple(number(float(x)) for x in vector_)


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b))


def minus(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(a, b):
    return tuple(x * b for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def squared(v):
    return dot(v, v)


def axes(chart):
    origin = vector(chart["origin"], 3)
    u, v = (vector(chart[key], 3) for key in ("u_axis", "v_axis"))
    require(all(sum(abs(x) for x in direction) == 1 and all(x in (-1, 0, 1) for x in direction)
                for direction in (u, v)) and dot(u, v) == 0, "Chart is not an exact signed coordinate frame")
    return origin, u, v


def lift(frame, uv, *, displacement=False):
    origin, u, v = frame
    projected = plus(scale(u, uv[0]), scale(v, uv[1]))
    return projected if displacement else plus(origin, projected)


def pack_seed(chart, exact_world):
    frame = axes(chart)
    a, u, v = frame
    offset = minus(exact_world, a)
    intended = dot(offset, u), dot(offset, v)
    require(lift(frame, intended) == exact_world, "Intended seed is outside the exact native chart")
    packed = tuple(map(float, intended))
    records = [scalar(x) for x in packed]
    actual = vector(records, 2)
    return {"packed_uv": packed, "packed_bits": records, "intended_uv": intended,
            "intended_world": exact_world, "represented_uv": actual,
            "represented_world": lift(frame, actual), "uv_delta": minus(actual, intended)}


def clip_proof(a, b, rect):
    """Intersection [0,1] with the exact strict rectangle inequalities."""
    lo, hi, lc, hc = Fraction(0), Fraction(1), True, True
    for i, (left, right) in enumerate(rect):
        delta = b[i] - a[i]
        if delta == 0:
            if not left < a[i] < right:
                return None, {"axis": i, "constant": a[i], "open_bounds": (left, right)}
            continue
        low, high = sorted(((left - a[i]) / delta, (right - a[i]) / delta))
        if low >= lo:
            lo, lc = low, False
        if high <= hi:
            hi, hc = high, False
        if lo > hi or (lo == hi and not (lc and hc)):
            return None, {"axis": i, "interval": (lo, lc, hi, hc)}
    return (lo, lc, hi, hc), None


def clip_open_segment(a, b, rect):
    return clip_proof(a, b, rect)[0]


def path_key(path):
    return "/".join(map(str, path)) if isinstance(path, (tuple, list)) else path


def tolerance(row, key):
    result = binary(row.get(key))
    require(result >= 0, f"Negative native tolerance: {key}")
    return result


def observed_line(row, size):
    require(row.get("kind") == "GeomAbs_Line" and row.get("parameterization") == "native-affine-line",
            "Missing native line parameterization evidence")
    origin, direction = (vector(row[k], size) for k in ("origin", "direction"))
    lo, hi = vector(row["bounds"], 2)
    q0, q1 = vector(row["directed_bounds"], 2)
    require(lo < hi and {q0, q1} == {lo, hi} and squared(direction) > 0,
            "Incomplete native line range or directed parameter bounds")
    values = row.get("values")
    require(isinstance(values, (list, tuple)) and len(values) == 2, "Missing actual native endpoint Values")
    values = tuple(vector(p, size) for p in values)
    if q0 > q1:
        values = values[::-1]
    start, span = plus(origin, scale(direction, q0)), scale(direction, q1 - q0)
    return start, span, values


def residual(first, second, limit):
    delta = minus(second, first)
    norm = squared(delta)
    return {"signed_residual_mm": delta, "squared_norm_mm2": norm, "threshold_mm": limit,
            "exact": not norm, "bounded": norm <= limit**2}


def verify_occurrence(observer, owner, row, *, key="path"):
    require(observer.owns_occurrence(owner, row["handle"], path_key(row[key])) is True,
            f"Unverified native ownership: {row.get(key)}")


def certify_coedge(owner, face_row, coedge_row, observer):
    e, f = coedge_row, face_row
    verify_occurrence(observer, owner, f, key="occurrence_path")
    verify_occurrence(observer, owner, e)
    adaptor_3d_edge = e.get("adaptor_3d_edge")
    require(adaptor_3d_edge is not None
            and observer.is_equal(e["handle"], e["adaptor_edge"]) is True
            and observer.is_equal(f["handle"], e["adaptor_face"]) is True
            and observer.is_same(e["handle"], adaptor_3d_edge) is True
            and observer.is_equal(e["handle"], adaptor_3d_edge) is True
            and observer.owns_occurrence(owner, adaptor_3d_edge, path_key(e["path"])) is True,
            "Wrong native curve adaptor edge/face association")
    require(e.get("degenerated") is False and f.get("surface_type") == "GeomAbs_Plane",
            "Unsupported degenerate coedge or nonplanar trim")
    require(e.get("storage") in (None, "stored", "computed")
            and (e.get("storage") is not None or bool(e.get("storage_reason"))),
            "Missing native pcurve storage disclosure")
    if e.get("storage") is not None:
        require(e.get("storage_evidence"), "Storage classification has no native provenance")
    frame = axes(f["chart"])
    vertices = e["vertices"]
    require(len(vertices) == 2, "Incomplete native endpoints")
    for vertex in vertices:
        verify_occurrence(observer, owner, vertex)
    require(observer.is_same(vertices[0]["handle"], vertices[1]["handle"]) is False,
            "Degenerate native endpoint identity")
    v0, dv, uv_values = observed_line(e["curve2d"], 2)
    c0, dc, values3d = observed_line(e["curve3d"], 3)
    points = [vector(v["xyz"], 3) for v in vertices]
    require(points[0] != points[1], "Degenerate native endpoint coordinates")
    u0, du = lift(frame, v0), lift(frame, dv, displacement=True)
    u = (u0, plus(u0, du))
    c = (c0, plus(c0, dc))
    uv = (v0, plus(v0, dv))
    surface = e["surface_values"]
    require(len(surface) == 2, "Missing native surface endpoint evaluations")
    surface = tuple(vector(p, 3) for p in surface)
    if vector(e["curve2d"]["directed_bounds"], 2)[0] > vector(e["curve2d"]["directed_bounds"], 2)[1]:
        surface = surface[::-1]
    face_tol = tolerance(f, "face_tolerance")
    edge_tol = tolerance(e, "tolerance")
    limit = min(EPS, face_tol, edge_tol)
    checks = []
    for i in range(2):
        require(rounded(uv[i]) == uv_values[i]
                and rounded(lift(frame, uv_values[i])) == surface[i],
                "Native UV or surface Value differs from its exact rounded affine")
        quantities = {"U": u[i], "C": c[i], "N": values3d[i], "S": surface[i], "X": points[i]}
        vertex_tol = tolerance(vertices[i], "tolerance")
        vertex_limit = min(limit, vertex_tol)
        pairs = []
        for j, (left, a) in enumerate(quantities.items()):
            for right, b in list(quantities.items())[j + 1:]:
                if (left, right) == ("U", "S"):
                    continue
                bound = vertex_limit if "X" in (left, right) else limit
                pairs.append({"quantities": [left, right], **residual(a, b, bound)})
        rounded_c = rounded(c[i])
        checks.append({"quantities": quantities, "pairs": pairs, "vertex_tolerance_mm": vertex_tol,
                       "vertex_threshold_mm": vertex_limit,
                       "v2_native_value_component_exact": [x == y for x, y in zip(rounded_c, values3d[i])],
                       "v2_native_value_signed_residual_mm": minus(values3d[i], rounded_c),
                       "v2_analytic_vertex_exact": c[i] == points[i], "v2_uv_vertex_exact": u[i] == points[i]})
    maximum = max(squared(minus(c[i], u[i])) for i in range(2))
    proof = {"threshold_mm": limit, "face_tolerance_mm": face_tol, "edge_tolerance_mm": edge_tol,
             "v2_exact_intercept": c0 == u0, "v2_exact_slope": dc == du,
             "signed_intercept_mm": minus(c0, u0), "signed_slope_mm": minus(dc, du),
             "max_affine_squared_mm2": maximum, "endpoint_checks": checks}
    native_direction = minus(points[1], points[0])
    proof["directed_dots_mm2"] = {
        "uv": sum(a * b for a, b in zip(du, native_direction)),
        "3d": sum(a * b for a, b in zip(dc, native_direction)),
    }
    if any(value <= 0 for value in proof["directed_dots_mm2"].values()):
        exc = ValueError("Native directed affine disagrees with ordered endpoints")
        exc.evidence = proof
        raise exc
    if maximum > limit**2 or not all(row["bounded"] for check in checks for row in check["pairs"]):
        exc = ValueError("Native 3D affine or endpoint corroboration exceeds its registered tolerance")
        exc.evidence = proof
        raise exc
    return {"start_xyz": u[0], "end_xyz": u[1], "start_uv": uv[0], "end_uv": uv[1],
            "storage": e.get("storage"), "corroboration": proof}


def segment_relation(a, b, c, d):
    """Classify intersection of two nondegenerate closed rational segments."""
    u, v, w = minus(b, a), minus(d, c), minus(c, a)
    area = cross(u, v)
    if area:
        t, s = cross(w, v) / area, cross(w, u) / area
        return (plus(a, scale(u, t)),) if 0 <= t <= 1 and 0 <= s <= 1 else ()
    if cross(u, w):
        return ()
    component = 0 if u[0] else 1
    lo, hi = sorted(((c[component] - a[component]) / u[component],
                     (d[component] - a[component]) / u[component]))
    lo, hi = max(lo, 0), min(hi, 1)
    if lo > hi:
        return ()
    ends = (plus(a, scale(u, lo)), plus(a, scale(u, hi)))
    return ends[:1] if lo == hi else ends


def closed_ring(proofs):
    segments = [(p["start_uv"], p["end_uv"]) for p in proofs]
    require(len(segments) >= 3, "Too few edges to define a planar trim")
    n = len(segments)
    for i, (a, b) in enumerate(segments):
        require(a != b and b == segments[(i+1) % n][0], "Exact UV wire closure failed")
        for j in range(i+1, n):
            intersect = segment_relation(a, b, *segments[j])
            expected = (b,) if j == i+1 else (a,) if i == 0 and j == n-1 else ()
            require(intersect == expected, "Non-simple native planar trim")
    require(sum(cross(a, b) for a, b in segments) != 0, "Zero-area planar trim")
    return segments


def endpoint_ok(row):
    if not isinstance(row, dict):
        return False
    state, data = row.get("state"), row.get("brep")
    return (isinstance(state, dict) and state.get("valid") is True and state.get("observation_stable") is True
            and state.get("error") is None and row.get("error") is None
            and isinstance(data, bytes) and bool(data) and sha(data) == state.get("sha256"))


def same_endpoint(before, after):
    return endpoint_ok(before) and endpoint_ok(after) and before == after


def parent_key(path, inventory):
    ancestor = path.rpartition("/")[0]
    while ancestor and ancestor not in inventory:
        ancestor = ancestor.rpartition("/")[0]
    return ancestor


def direct_children(parent, kind, inventory):
    return {path for path,row in inventory.items()
            if row["shape_type"]==kind and parent_key(path,inventory)==parent}


def face_proof(owner, face, observer, inventory, emit, label):
    ordered = face["coedges"]
    wires = face["wire_inventory"]
    require(len(wires) == 1 and wires[0].get("outer") is True, "Unexpected or ambiguous native wire roster")
    wire, = wires
    verify_occurrence(observer, owner, wire)
    face_path, wire_path = path_key(face["occurrence_path"]), path_key(wire["path"])
    require(parent_key(wire_path,inventory) == face_path, "Trim wire not owned by expected face occurrence")
    child_paths = direct_children(wire_path,"TopAbs_EDGE",inventory)
    direct_wire_paths = direct_children(face_path,"TopAbs_WIRE",inventory)
    paths = [path_key(row["path"]) for row in ordered]
    require(len(paths) == len(set(paths)) and set(paths) == child_paths == set(map(path_key,wire["coedge_paths"]))
            and len(wire["coedge_paths"]) == len(paths) and direct_wire_paths == {wire_path},
            "Incomplete or duplicate independent native wire/coedge inventory")
    for item, key in ((face,"occurrence_path"), (wire,"path")):
        k = path_key(item[key])
        require(k in inventory and observer.is_equal(item["handle"], inventory[k]["handle"]) is True,
                "Trim face or wire does not resolve to the native inventory")
    out = {}
    for e in ordered:
        path = path_key(e["path"])
        require(observer.is_equal(e["handle"], inventory[path]["handle"]) is True,
                "Coedge identity or orientation differs from native roster")
        vertex_paths = {path_key(v["path"]) for v in e["vertices"]}
        require(len(vertex_paths) == 2 and vertex_paths == direct_children(path,"TopAbs_VERTEX",inventory),
                "Incomplete native vertex occurrence roster")
        for vertex in e["vertices"]:
            direct = inventory[path_key(vertex["path"])]
            require(observer.is_equal(vertex["handle"], direct["handle"]) is True
                    and ("xyz" not in direct or direct["xyz"] == vertex["xyz"])
                    and ("xyz_mm" not in direct or [scalar(x) for x in direct["xyz_mm"]]==vertex["xyz"]),
                    "Native vertex occurrence differs from direct inventory")
        try:
            proof = certify_coedge(owner, face, e, observer)
        except ValueError as exc:
            if getattr(exc, "evidence", None) is not None:
                emit(f"{label}-coedge-failed-{len(out)}", {"path": path, "proof": exc.evidence})
            raise
        out[path] = proof
    emit(f"{label}-affine", {"face":face["path"],"coedges":out})
    segments = closed_ring(tuple(out.values()))
    normal = vector(face["outward_normal"], 3)
    _, u, v = axes(face["chart"])
    cross3 = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
    require(vector(face["geometric_normal"], 3) == cross3 and normal in (cross3,scale(cross3,-1)),
            "Invalid signed native face normals or parametric axis provenance")
    return out, segments


def normalized_inventory(bundle, observer):
    entries = bundle["owner_inventory"]
    inventory = {path_key(row["path"]): row for row in entries}
    require(len(inventory) == len(entries) and all(inventory), "Duplicated or unidentified owner occurrence")
    owner = bundle["owner"]
    require(bundle["owner_id"] in inventory
            and observer.is_equal(owner, inventory[bundle["owner_id"]]["handle"]) is True,
            "Unexpected native owner root identity")
    require(all(key == bundle["owner_id"] or parent_key(key,inventory) for key in inventory),
            "Disconnected direct owner occurrence roster")
    return inventory


def ring_match(a, b):
    if len(a) != len(b):
        return False
    return any(a == (*b[i:],*b[:i]) for i in range(len(b)))


def control_geometry(label, face, domain, coedges, expected_normal, spec):
    axis, bounds = domain
    which = "lower" if label.endswith(".lower") else "upper"
    ring_key = {
        ("stepped","upper"): "positive_upper_L", ("notch","upper"): "truncated_upper",
        ("overlap","lower"): "overlap_lower",
    }.get((label.partition(".")[0],which),f"default_{which}")
    fixed = number(22.01) if label == "off-plane.upper" else Fraction(22)
    expected = tuple((fixed,number(float(bounds[0]+number(s))),number(float(Z+number(t))))
                     for s,t in reversed(spec[ring_key]))
    if label == "reversed.upper":
        expected = expected[::-1]
    actual = tuple(tuple(vector(e["vertices"][0]["xyz"],3)) for e in face["coedges"])
    require(ring_match(actual, expected), f"Control native ring differs from preregistration: {label}")
    require(vector(face["outward_normal"],3) == expected_normal, f"Wrong observed control normal: {label}")


def seed_world(axis, fixed, longitudinal, relative_z):
    return (longitudinal, fixed, Z+relative_z) if axis == 0 else (fixed,longitudinal,Z+relative_z)


def min_distance(point, segments):
    def distance(a, b):
        v = minus(b, a)
        t = max(Fraction(0), min(Fraction(1), dot(minus(point,a),v)/squared(v)))
        return squared(minus(point,plus(a,scale(v,t))))
    return min(distance(a, b) for a,b in segments)


def winding_at(point, segments):
    count = 0
    for a,b in segments:
        side = cross(minus(b,a),minus(point,a))
        if a[1] <= point[1] < b[1] and side > 0:
            count += 1
        elif b[1] <= point[1] < a[1] and side < 0:
            count -= 1
    return count


def observe_seed(bundle, observer, face, segments, world, rect, s_axis, label, emit):
    deadline()
    proof = pack_seed(face["chart"],world)
    owner, handle = bundle["owner"], face["handle"]
    before = {"face_path":face["path"], "seed":proof}
    try:
        baseline = before["owner_before"] = observer.snapshot(owner)
        face_baseline = before["queried_face_before"] = observer.snapshot(handle)
        require(same_endpoint(bundle["before"],baseline) and endpoint_ok(face_baseline),
                "Invalid starting native classifier endpoint")
    except Exception as exc:
        emit(label, {**before,"error":str(exc),"partial":getattr(exc,"evidence",None)})
        raise
    point = proof["represented_uv"]
    represented = proof["represented_world"]
    distance = min_distance(point,segments)
    margin = max(EPS,UV_TOL,tolerance(face,"face_tolerance"),
                 *(tolerance(e,"tolerance") for e in face["coedges"]),
                 *(tolerance(v,"tolerance") for e in face["coedges"] for v in e["vertices"]))
    s,t = represented[s_axis],represented[2]-Z
    winding = winding_at(point,segments)
    evidence = {"face_path":face["path"],"seed":proof,"s_t":(s,t),"winding":winding,
                "clearance_squared_mm2":distance,"tolerance_mm":margin,
                "owner_before":baseline,"queried_face_before":face_baseline}
    if not (rect[0][0]<s<rect[0][1] and rect[1][0]<t<rect[1][1] and distance>margin**2):
        emit(label, {**evidence,"error":"Insufficient represented seed clearance or outside registered cell"})
        raise ValueError("Insufficient represented seed clearance or outside registered cell")
    try:
        raw = observer.classify(handle,proof["packed_uv"],**CLASSIFIER)
    except Exception as exc:
        emit(label, {**evidence,"error":str(exc),"partial":getattr(exc,"evidence",None)})
        raise
    measured = {**evidence, "observation":raw}
    emit(f"{label}-measured", measured)
    post = {}
    errors = {}
    for key, item in (("owner_after", owner), ("queried_face_after", handle)):
        try:
            post[key] = observer.snapshot(item)
        except Exception as exc:
            errors[key] = {"error":f"{type(exc).__name__}: {exc}",
                           "partial":getattr(exc,"evidence",None)}
    if errors:
        emit(label, {**measured, **post, "post_snapshot_errors":errors})
        raise ValueError("Independent classifier post-snapshot failed")
    after, face_after = post["owner_after"], post["queried_face_after"]
    emit(label, {**measured, **post})
    state = "IN" if winding else "OUT"
    require(raw.get("face_path")==face["path"] and raw.get("packed_uv")==proof["packed_bits"]
            and raw.get("packed_uv_after")==proof["packed_bits"] and raw.get("state")==state
            and raw.get("no_wires") is False and type(raw.get("rejected")) is bool
            and not (state=="IN" and raw["rejected"])
            and raw.get("uv_tol")==CLASSIFIER["uv_tol"] and raw.get("use_bbox") is False
            and raw.get("gap_check_tol")==CLASSIFIER["gap_check_tol"]
            and raw.get("error") is None
            and same_endpoint(baseline,after) and raw.get("before")==baseline and raw.get("after")==after
            and same_endpoint(face_baseline,face_after) and raw.get("face_before")==face_baseline
            and raw.get("face_after")==face_after, "Native UV classifier proof or immutable endpoints disagree")
    return state


def known_source(bundle, archived, raw, observer):
    before = bundle["before"]
    reference = archived["before"]["state"]
    state = before["state"]
    require(bundle["source_brep_sha256"] == sha(raw) and before["brep"] == raw
            and archived["errors"] == [] and archived["before"] == archived["after"],
            "Retained P BREP identity or archived census differs")
    for key in ("root_type","free","placement","orientation","shape_counts","flags","closed",
                "shells_closed","solid_count","occurrences"):
        require(state.get(key) == reference.get(key),f"Known 069 readback state differs: {key}")
    a,b = reference["properties"],state["properties"]
    inertia_a, inertia_b = tuple(x for row in a["central_inertia_mm5"] for x in row),tuple(
        x for row in b["central_inertia_mm5"] for x in row)
    require(len(inertia_a)==len(inertia_b)==9 and all(type(x) in (int,float) and math.isfinite(x)
                for x in (*inertia_a,*inertia_b,a["volume_mm3"],b["volume_mm3"]))
            and math.dist(inertia_a,inertia_b)<=1e-7+1e-9*math.hypot(*inertia_a)
            and math.dist(a["com_mm"],b["com_mm"])<1e-4
            and all(math.dist(x,y)<.002 for x,y in zip(a["bounds_mm"],b["bounds_mm"]))
            and math.isclose(a["volume_mm3"],b["volume_mm3"],rel_tol=2e-6,abs_tol=1e-6),
            "Retained P strict properties differ from the archived baseline")
    owner = bundle["owner"]
    inventory = normalized_inventory(bundle,observer)
    expected = {path_key(row["path"]):row for row in archived["occurrences"]}
    require(len(expected)==len(archived["occurrences"]) and set(inventory)==set(expected),
            "Known 069 direct occurrence roster differs")
    flags = reference["flags"][1:]
    require(len(flags)==len(expected), "Archived flags do not match the full occurrence roster")
    archived_tol = {}
    for (key, saved), row_flags in zip(expected.items(),flags):
        current = inventory[key]
        for field in ("identity","orientation","shape_type","transform","xyz_mm"):
            require(current.get(field)==saved.get(field),f"Known 069 occurrence {field} differs: {key}")
        if key != "P":
            require(observer.owns_occurrence(owner,current["handle"],key) is True,
                    "Retained source occurrence is not live-owned")
        if saved["shape_type"] in ("TopAbs_FACE","TopAbs_EDGE","TopAbs_VERTEX"):
            archived_tol[key] = scalar(float.fromhex(row_flags[-1]))
            require(current["tolerance"]==archived_tol[key],"Known archived occurrence tolerance differs")
    prior_faces = {row["id"]:row for row in archived["faces"]}
    wanted_faces = {p for row in TARGETS.values() for p in row[2:4]}
    require(set(bundle["edges"])==set(TARGETS) and set(bundle["faces_by_path"])==wanted_faces,
            "Incomplete retained E5/E6 face/edge roster")
    require(len(archived["edges"])==24 and len(archived["vertices"])==16,
            "Known retained unique shape inventory differs")
    for label,face in bundle["faces_by_path"].items():
        old = prior_faces[label]
        fpath = path_key(old["path"])
        require(path_key(face["occurrence_path"])==fpath and face["face_tolerance"]==archived_tol[fpath]
                and face["surface_type"]==old["surface_type"] and all(
                    face[k]==[scalar(x) for x in old[k]] for k in ("outward_normal","geometric_normal"))
                and all(face["chart"][k]==[scalar(x) for x in old[n]] for k,n in
                        (("origin","surface_origin_mm"),("u_axis","surface_x_dir"),("v_axis","surface_y_dir"))),
                "Known 069 face association, normals or tolerance differs")
        wire, = old["wires"]
        uses = {path_key(["P",*row["path"]]):row for row in wire["edge_uses"]}
        require(set(uses)=={path_key(row["path"]) for row in face["coedges"]},
                "Known 069 signed coedge roster differs")
        for edge in face["coedges"]:
            path = path_key(edge["path"])
            old_use = uses[path]
            prior = archived["edges"][old_use["edge"]]
            curve = edge["curve3d"]
            require(curve["bounds"]==[scalar(x) for x in prior["parameter_range"]]
                    and curve["values"]==[[scalar(x) for x in v] for v in prior["curve_endpoints_mm"]]
                    and curve["kind"]==prior["curve_type"] and edge["degenerated"] is prior["degenerated"]
                    and edge["tolerance"]==archived_tol[path],
                    "Known 069 3D range, Value, kind or tolerance differs")
            for v,name in zip(edge["vertices"],("start","end")):
                require(v["xyz"]==[scalar(x) for x in archived["vertices"][old_use[name]]]
                        and v["tolerance"]==archived_tol[path_key(v["path"])]
                        and expected[path_key(v["path"])]["identity"]==old_use[name],
                        "Known 069 directed endpoint or tolerance differs")
    return inventory


def check_construction(bundle, faces, seam, bounds, observer):
    case = bundle["case"]
    construction = bundle["construction"]
    require(set(construction)=={"lower","upper"}, "Incomplete measured control construction orientation")
    for side in ("lower","upper"):
        record = construction[side]
        ordinary = bounds if side == "lower" else bounds[::-1]
        require(vector(record["natural_outward_normal"],3)==(1,0,0)
                and vector(record["ordinary_outward_normal"],3)==(-1,0,0)
                and vector(record["natural_shared_s"],2)==ordinary[::-1]
                and vector(record["ordinary_shared_s"],2)==ordinary
                and observer.is_same(record["natural_face"],record["face"]) is True
                and observer.is_equal(record["natural_face"],record["face"]) is False,
                "Native constructed face did not preserve expected reversal")
        if case != "reversed":
            require(observer.is_equal(record["face"],faces[side]["handle"]) is True,
                    "Constructed control face was replaced")
    if case == "reversed":
        base = bundle["orientation_base"]
        require(same_endpoint(base["before"],base["after"])
                and same_endpoint(base["before"],observer.snapshot(base["owner"])),
                "Orientation base owner changed")
        for side in ("lower","upper"):
            face = base["faces"][side]
            require(observer.owns_occurrence(base["owner"],face["handle"],
                                             path_key(face["occurrence_path"])) is True
                    and observer.is_same(faces[side]["handle"],face["handle"]) is True
                    and observer.is_equal(faces[side]["handle"],face["handle"]) is (side=="lower")
                    and observer.is_equal(construction[side]["face"],face["handle"]) is True,
                    "Comparison is not one reversed upper occurrence from the native base")
        first,second = [next(e for e in base["faces"][side]["coedges"] if e["seam"])
                        for side in ("lower","upper")]
        require(observer.is_same(first["handle"],second["handle"]) is True
                and observer.is_same(first["handle"],seam["lower"]["handle"]) is True,
                "Orientation comparison replaced the shared native edge")


def evaluate_edge(bundle, name, observer, emit, inventory, spec):
    case = bundle["case"]
    row = bundle["edges"][name]
    axis, bounds = row["s_axis"],vector(row["s_bounds"],2)
    if case=="P":
        s_axis, s_bounds, lower, upper, expected_edge = TARGETS[name]
        require((axis,bounds,row["lower_face_path"],row["upper_face_path"])==(s_axis,s_bounds,lower,upper),
                "Unexpected fixed target edge or incident face roster")
    else:
        require(axis==1 and bounds==SYNTHETIC_BOUNDS and
                (row["lower_face_path"],row["upper_face_path"])==(f"{name}/lower",f"{name}/upper"),
                "Unexpected registered control pair domain")
    faces = {k:bundle["faces_by_path"][row[f"{k}_face_path"]] for k in ("lower","upper")}
    require(observer.is_same(faces["lower"]["handle"],faces["upper"]["handle"]) is False,
            "Incident native face occurrences are not distinct")
    proofs, rings, seam, spans = {},{},{},{}
    support_axis = 1-axis
    constant = Fraction(22) if axis==1 else number(193.25)
    reversed_control, off_plane = case=="reversed",case=="off-plane"
    for side,f in faces.items():
        label = f"{name}.{side}"
        proofs[side],rings[side] = face_proof(bundle["owner"],f,observer,inventory,emit,label)
        path = path_key(row["seam_paths"][side])
        require(path in proofs[side], "Missing exact shared seam coedge")
        seam[side] = next(e for e in f["coedges"] if path_key(e["path"])==path)
        if case=="P":
            require(inventory[path]["identity"]==expected_edge, "Wrong retained shared edge identity")
        actual_fixed = number(22.01) if off_plane and side=="upper" else constant
        endpoints = (proofs[side][path]["start_xyz"],proofs[side][path]["end_xyz"])
        spans[side] = tuple(v[axis] for v in endpoints)
        require(set(endpoints)=={seed_world(axis,actual_fixed,x,Fraction(0)) for x in bounds},
                "Native trim differs from the exact shared seam")
        require(all(v[support_axis]==actual_fixed for q in proofs[side].values()
                    for v in (q["start_xyz"],q["end_xyz"])), "Native trim is off its required support")
        sign = 1 if reversed_control and side=="upper" else -1
        expected_normal = tuple(Fraction(sign if i==support_axis else 0) for i in range(3))
        require(vector(f["outward_normal"],3)==expected_normal, "Incorrect observed signed support")
        if case!="P":
            control_geometry(label,f,(axis,bounds),proofs[side],expected_normal,spec)
    first,second = seam["lower"],seam["upper"]
    native_shared = observer.is_same(first["handle"],second["handle"])
    same_ends = [
        observer.is_same(a["handle"],b["handle"])
        for a,b in zip(sorted(first["vertices"],key=lambda v:vector(v["xyz"],3)),
                       sorted(second["vertices"],key=lambda v:vector(v["xyz"],3)))
    ]
    if case!="P":
        check_construction(bundle,faces,seam,bounds,observer)
    if off_plane:
        require(native_shared is False and same_ends==[False,False]
                and spans["lower"]==bounds and spans["upper"]==bounds[::-1],
                "Off-plane control did not demonstrate both registered faults")
        emit(f"{name}-specific-negative",{
            "actual_upper_support":number(22.01),"lower_support":constant,
            "offset":number(22.01)-constant,"native_shared_edge":native_shared,"same_endpoints":same_ends,
        })
        return {"qualified":True,"strip_qualified":False,"native_query_count":0,
                "rejection_codes":["offset-support","different-shared-edge"]}
    require(native_shared is True and same_ends==[True,True],
            "Incident curves lack exact shared seam native identity")
    if reversed_control:
        require(spans["lower"]==spans["upper"]==bounds
                and observer.is_equal(first["handle"],second["handle"]) is True,
                "Reversed control did not preserve native shared edge with the same directed use")
        emit(f"{name}-specific-negative",{"native_shared_edge":native_shared,"directed_uses":spans,
                                         "native_outward_normal":faces["upper"]["outward_normal"]})
        return {"qualified":True,"strip_qualified":False,"native_query_count":0,
                "rejection_codes":["opposite-normal","same-directed-use"]}
    require(observer.is_equal(first["handle"],second["handle"]) is False
            and spans["lower"]==spans["upper"][::-1], "Incorrect signed exact shared seam")
    checks,crossings=[],[]
    for side,items in proofs.items():
        for path,proof in items.items():
            xy = [(v[axis],v[2]-Z) for v in (proof["start_xyz"],proof["end_xyz"])]
            for cell,z_limits in (("lower",(-H,Fraction(0))),("upper",(Fraction(0),H))):
                hit,excluded = clip_proof(*xy,(bounds,z_limits))
                evidence = {"coedge":path,"face":side,"strip":cell,"local_endpoints":xy,
                            "interval":hit,"exclusion":excluded}
                checks.append(evidence)
                if hit is not None:
                    crossings.append(evidence)
    emit(f"{name}-strip-intersections",{"checks":checks,"crossings":crossings})
    expected_negative = case in ("notch","overlap")
    require(expected_negative or not crossings, "Native trim crosses a fixed open strip")
    wanted_side = "upper" if case=="notch" else "lower"
    if expected_negative:
        require(crossings and all(x["face"]==wanted_side and x["strip"]=="upper" for x in crossings),
                "Native control did not show the expected narrow strip crossing")
    calls = 0
    for side,f in faces.items():
        for cell,z_limits in (("lower",(-H,Fraction(0))),("upper",(Fraction(0),H))):
            world = seed_world(axis,constant,sum(bounds)/2,sum(z_limits)/2)
            state = observe_seed(bundle,observer,f,rings[side],world,(bounds,z_limits),axis,
                                 f"{name}-{side}-{cell}-seed",emit)
            require(state==("IN" if side==cell else "OUT"), "Unexpected central UV seed membership")
            calls += 1
    witness = []
    if expected_negative:
        raw = spec["truncated_witness" if case=="notch" else "overlap_witness"]
        world = seed_world(axis,constant,bounds[0]+number(raw["s"]),number(raw["t"]))
        for side,f in faces.items():
            witness.append(observe_seed(bundle,observer,f,rings[side],world,(bounds,(0,H)),axis,
                                        f"{name}-{side}-control-witness",emit))
            calls += 1
        require(witness==raw["expected"], "Narrow-feature control witness did not show the prescribed states")
    return {"qualified":True,"strip_qualified":not crossings,"native_query_count":calls,
            "substrip_witness_states":witness,"crossing_segments":crossings}


def evaluate_case(bundle, observer, emit):
    case = bundle["case"]
    require(case in (*CONTROL_NAMES,"P") and not bundle.get("error")
            and same_endpoint(bundle["before"],bundle["after"])
            and same_endpoint(bundle["before"],observer.snapshot(bundle["owner"])),
            "Invalid or changed native owner observation")
    inventory = normalized_inventory(bundle,observer)
    expected = TARGET_NAMES if case=="P" else (case,)
    require(set(bundle["edges"])==set(expected), "Missing or extra edge dossiers")
    if case!="P":
        require(set(bundle["faces_by_path"])=={f"{case}/lower",f"{case}/upper"},
                "Unexpected control face membership")
    spec = protocol()["controls"]
    results = {name:evaluate_edge(bundle,name,observer,emit,inventory,spec) for name in expected}
    require(same_endpoint(bundle["before"],observer.snapshot(bundle["owner"])), "Native owner changed during case")
    return {"qualified":True,"strip_qualified":True,"edges":results} if case=="P" else results[case]


def checkout(path):
    file = ROOT / path
    require(file.resolve()==file and file.is_file(), f"Unsafe or missing source file: {path}")
    return file.read_bytes()


def protocol():
    raw = checkout(PROTOCOL)
    require(sha(raw)==PROTOCOL_SHA, "Changed 070 adopted protocol")
    return json.loads(raw)


def git(*args):
    env = {**os.environ, "GIT_NO_LAZY_FETCH":"1","GIT_NO_REPLACE_OBJECTS":"1"}
    return subprocess.check_output(("git",*args),cwd=ROOT,env=env)


def verify_member(zip_path, pin):
    name = pin.get("member")
    require(isinstance(name,str) and not name.startswith("/") and "\\" not in name
            and all(part not in ("",".","..") for part in name.split("/"))
            and PurePosixPath(name).as_posix() == name, "Unsafe archive member path")
    try:
        with ZipFile(zip_path) as archive:
            matching = [x for x in archive.infolist() if x.filename==name]
            require(len(matching)==1 and not matching[0].is_dir() and
                    0<matching[0].file_size==pin["bytes"]<=4*MiB, "Unexpected archive member size or identity")
            raw = archive.read(matching[0])  # ZipFile checks CRC of the selected member.
    except (BadZipFile,OSError,KeyError,TypeError,EOFError) as exc:
        raise ValueError("Invalid retained source archive member") from exc
    require(sha(raw)==pin["sha256"],"Retained archive member hash does not match the pin")
    return raw


def expand(data, limit=32*MiB):
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        body = stream.read(limit+1)
    require(len(body)<=limit,"Retained expanded source exceeds its fixed limit")
    return body


def verify_inputs():
    binding = BINDING.get()
    require(binding is not None,"Missing fixed hosted 070 source binding")
    parent, pin_digest = binding
    head = os.environ.get("GITHUB_SHA","")
    require(os.environ.get("GITHUB_ACTIONS")=="true"
            and os.environ.get("GITHUB_REF")==f"refs/heads/dispatch/mechanical-r2/{MODE}"
            and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
            and all(re.fullmatch(r"[0-9a-f]{40}",x) for x in (head,parent))
            and re.fullmatch(r"[0-9a-f]{64}",pin_digest),"Invalid hosted 070 source binding")
    require(git("rev-list","--parents","-n","1","HEAD").decode().split()==[head,parent],
            "Checkout differs from the reviewed marker and source")
    request = f"configs/dispatch/{MODE}-request.json"
    require(git("diff-tree","--no-commit-id","--name-status","-r",head).decode().splitlines()==[f"A\t{request}"],
            "Marker does not contain only its request")
    require(json.loads(git("cat-file","blob",f"{head}:{request}"))==
            {"schema_version":1,"mode":MODE,"event":"push","source_commit":parent},
            "Unexpected 070 dispatch request identity")
    scope_raw, protocol_raw = checkout(SCOPE), checkout(PROTOCOL)
    require(sha(scope_raw)==SCOPE_SHA and sha(protocol_raw)==PROTOCOL_SHA,"Unexpected adopted 070 scope")
    prior = json.loads(protocol_raw)["comparison_069"]
    frozen = prior["closure"]
    extra = {SCOPE,PROTOCOL,f"experiments/{Path(__file__).name}",NATIVE.replace(".","/")+".py"}
    raw_pins = checkout(PINSET)
    require(sha(raw_pins)==pin_digest and raw_pins==git("cat-file","blob",f"{parent}:{PINSET}"),
            "Pinset does not match the reviewed source")
    pins = json.loads(raw_pins)
    current = pins["executing_source_hashes"]
    require(set(pins)=={"schema_version","mode","executing_source_hashes"} and
            pins["schema_version"]==1 and pins["mode"]==MODE and set(current)==set(frozen)|extra,
            "Unexpected exact 070 execution closure")
    blobs = {}
    for path,digest in current.items():
        data = checkout(path)
        require(sha(data)==digest and data==git("cat-file","blob",f"{parent}:{path}")
                and frozen.get(path,digest)==digest,f"Executing source hash differs: {path}")
        blobs[path]=data
    dirname, basename = prior["input_member"].rsplit("/",1)
    evidence = "research/evidence/mechanical-pcb8-topology-069/attempt01"
    receipt = json.loads(blobs[f"{evidence}/result-index.json"])
    acquisition = json.loads(blobs[f"{evidence}/acquisition.json"])
    manifest = json.loads(blobs[f"{evidence}/manifest.json"])
    terminal = json.loads(blobs[f"{evidence}/verified-terminal.json"])
    lineage = (str(prior["run"]),prior["marker"],prior["source"])
    require((receipt["run_id"],receipt["head"],receipt["source_commit"])==lineage
            and receipt["status"]==manifest["status"]=="failed" and receipt["eligible_final_verdict"] is False
            and (str(terminal["run"]),terminal["marker"],terminal["source"])==lineage
            and terminal["job"]==prior["job"]
            and (str(acquisition["run"]),acquisition["marker"])==lineage[:2]
            and acquisition["conclusion"]=="failure", "Unexpected historical 069 run and receipt identity")
    provenance = manifest["provenance"]
    require((provenance["github_run_id"],provenance["head_commit"],provenance["source_commit"])==lineage
            and manifest["historical_first_vertex_xyz_mm"] is None and manifest["historical_boolean_ancestry"] is None
            and manifest["continuity_qualified"] is False and not manifest["body_operations"]
            and manifest["error"]=="ValueError: Unqualified or ambiguous retained seam incidence",
            "Historical failure provenance or scope differs")
    artifacts = {item["kind"]:item for item in acquisition["artifacts"]}
    for kind in ("summary","stage"):
        path = f"{evidence}/provider-{kind}.zip"
        require(artifacts[kind]["sha256"]==sha(blobs[path])
                and artifacts[kind]["bytes"]==len(blobs[path]),"Historical provider ZIP receipt differs")
    summary_zip,stage_zip = (ROOT/f"{evidence}/provider-{kind}.zip" for kind in ("summary","stage"))
    for name,member in (("result-index.json","result-index.json"),("manifest.json","diagnostics/manifest.json")):
        data = blobs[f"{evidence}/{name}"]
        actual = verify_member(summary_zip,{"member":member,"sha256":sha(data),"bytes":len(data)})
        require(actual==data,"Historical summary ZIP evidence differs")
    inputs = {}
    indexed = {row["path"]:row for row in receipt["files"]}
    require(len(indexed)==len(receipt["files"]),"Duplicated historical indexed member")
    prefix = basename.removesuffix("-original.brep")
    for name in (basename,f"{prefix}-census.json.gz",f"{prefix}-readback.json.gz",
                 f"{prefix}-archived-state.json","manifest.json"):
        data = blobs[f"{evidence}/{name}"]
        row = indexed[name]
        require((row["bytes"],row["sha256"])==(len(data),sha(data))
                and (name=="manifest.json" or manifest["files"][name]["sha256"]==sha(data)),
                "Historical manifest/index linkage differs from selected member")
        inputs[name] = verify_member(stage_zip,{"member":f"{dirname}/{name}","bytes":len(data),"sha256":sha(data)})
        require(inputs[name]==data,"Historical stage ZIP evidence differs")
    selected = inputs[basename]
    require(len(selected)==prior["member_bytes"],"Unexpected original retained BREP size")
    readback = json.loads(expand(inputs[f"{prefix}-readback.json.gz"]))
    census = json.loads(expand(inputs[f"{prefix}-census.json.gz"]))
    state = json.loads(inputs[f"{prefix}-archived-state.json"])
    require(readback["proof"]["historically_comparable"] is True and readback["proof"]["strict_properties"] is True
            and readback["proof"]["changed"]==[] and readback["readback"]==census["before"]
            and census["before"]==census["after"] and census["before"]["brep"]["sha256"]==sha(selected)
            and state["sha256"]==sha(selected),"Historical P state does not link to retained readback and bytes")
    return {"selected_brep":selected,"archived_census":census,
            "provenance":{"mode":MODE,"source_commit":parent,"head_commit":head,"pinset_sha256":pin_digest,
                          "executing_source_hashes":current,"archived_source_hashes":frozen,
                          "member_hashes":{basename:sha(selected)},"comparison_069":list(lineage),
                          "scope_sha256":SCOPE_SHA,"protocol_sha256":PROTOCOL_SHA},
            "source_records":{"readback":readback,"archived_state":state}}


def verify_runtime():
    lock = checkout(LOCK)
    pins = dict(line.strip().split("==",1) for line in lock.decode().splitlines()
                if line.strip() and not line.lstrip().startswith("#"))
    observed = {name:metadata.version(name) for name in pins}
    threads = {key:os.environ.get(key) for key in THREADS}
    require(sys.version_info[:3]==(3,11,15) and len(pins)==58 and observed==pins and set(threads.values())=={"1"},
            "Native runtime differs from the fixed 58-package lock")
    return {"python":"3.11.15","packages":observed,"thread_env":threads,"lock_sha256":sha(lock),
            "executable":sys.executable}


def load_native():
    from importlib.util import module_from_spec, spec_from_file_location

    require(BINDING.get() is not None,"Native loader requires the verified hosted source binding")
    data = checkout(PINSET)
    require(sha(data)==BINDING.get()[1],"Native source pinset changed before import")
    pins = json.loads(data)["executing_source_hashes"]
    legacy = "experiments.mechanical_r2_pcb8_topology_native_069"
    for module in (legacy,NATIVE):
        path = module.replace(".","/")+".py"
        source = ROOT/path
        payload = checkout(path)
        require(sha(payload)==pins[path] and module not in sys.modules,
                "Native loader found an unexpected source or preloaded module")
        spec = spec_from_file_location(module,source)
        require(spec is not None and spec.origin==str(source) and spec.loader is not None,
                "Unexpected native module spec")
        loaded = module_from_spec(spec)
        sys.modules[module] = loaded
        try:
            # Execute those same verified source bytes, without cached or namespace loading.
            code = compile(payload,str(source),"exec")
            exec(code,loaded.__dict__)
            require(loaded.__file__==str(source) and loaded.__spec__.origin==str(source),
                    "Unexpected loaded native source origin")
        except BaseException:
            sys.modules.pop(module,None)
            raise
    return loaded


def compact(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


class EvidenceStore:
    def __init__(self,out,*,stored_limit=8*MiB,terminal_reserve=128*1024,
                 expanded_case_limit=32*MiB,expanded_total_limit=96*MiB):
        self.out = out
        self.limit = stored_limit
        self.reserve = terminal_reserve
        self.case_limit = expanded_case_limit
        self.total_limit = expanded_total_limit
        self.files = {}
        self.expanded = {}
        self.cases = {}
        self.stored = 0

    def retain_bytes(self,name,data):
        require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",name) and name!="manifest.json"
                and isinstance(data,bytes),"Invalid evidence file name or payload")
        row = {"path":name,"bytes":len(data),"sha256":sha(data)}
        if name in self.files:
            require(self.files[name]==row and (self.out/name).read_bytes()==data,"Changed retained evidence")
            return row
        require(self.stored+len(data)<=self.limit-self.reserve,"Stored evidence exceeds the fixed budget")
        with (self.out/name).open("xb") as stream:
            stream.write(data)
        self.stored += len(data)
        self.files[name] = row
        return row

    def retain_report(self,name,payload,*,case):
        data = compact(payload)
        names = self.cases.setdefault(case,set())
        require(sum(self.expanded[k] for k in names if k!=name)+len(data)<=self.case_limit
                and sum(v for k,v in self.expanded.items() if k!=name)+len(data)<=self.total_limit,
                "Expanded evidence exceeds the fixed budget")
        encoded = gzip.compress(data,mtime=0)
        require(len(encoded)<=4*MiB,"Compressed report exceeds the fixed budget")
        row = self.retain_bytes(name,encoded)
        names.add(name)
        self.expanded[name]=len(data)
        return {**row,"expanded_bytes":len(data),"expanded_sha256":sha(data)}

    def finish(self,manifest):
        data = compact({**manifest,"files":self.files})
        success = manifest["status"]=="diagnostic-completed"
        if len(data)>self.reserve:
            success=False
            short = {"status":"failed","error":"Manifest overflow",
                     "attempted_bytes":len(data),"attempted_sha256":sha(data),
                     "eligible_final_verdict":False}
            try:
                row=self.retain_report("attempted-manifest.json.gz",json.loads(data),case="terminal")
                with_row={**short,"attempted_manifest":row}
                if len(compact(with_row))<=self.reserve:
                    short=with_row
            except ValueError:
                pass
            data=compact(short)
        if len(data)>self.reserve or self.stored+len(data)>self.limit:
            raise OSError("Terminal evidence exceeds fixed capacity")
        with (self.out/"manifest.json").open("xb") as stream:
            stream.write(data)
        return success


def evidence(value, store):
    if isinstance(value,bytes):
        return store.retain_bytes(f"raw-{sha(value)}.brep",value)
    if isinstance(value,Fraction):
        return [value.numerator,value.denominator]
    if isinstance(value,dict):
        omit = {"handle","adaptor_edge","adaptor_3d_edge","adaptor_face","natural_face","face","owner"}
        return {k:evidence(v,store) for k,v in value.items()
                if k not in omit or isinstance(v,(str,dict,list,tuple,int,float,bool,type(None)))}
    if isinstance(value,(list,tuple)):
        return [evidence(v,store) for v in value]
    if isinstance(value,float) and not math.isfinite(value):
        return {"nonfinite_float":repr(value)}
    return value


def run(out):
    out.mkdir()
    store=EvidenceStore(out)
    manifest={"id":"mechanical-pcb8-local-trim-070","mode":MODE,"status":"failed","started_at":now(),
              "comparison_069":{"status":"failed","E5_whole_face_residual_mm":3.,"E6_whole_face_residual_mm":0.},
              "historical_first_vertex_xyz_mm":None,"historical_boolean_ancestry":None,
              "eligible_final_verdict":False,"local_trim_qualified":False,"qualified_controls":[],
              "qualified_edges":[],"evidence":[],"reached":[],"unreached":[*CONTROL_NAMES,"P"]}
    token=DEADLINE.set(time.monotonic()+240)
    try:
        source=verify_inputs()
        manifest["provenance"]=source.get("provenance",{})
        store.retain_bytes("retained-P-original.brep",source["selected_brep"])
        manifest["runtime"]=verify_runtime()
        observer=load_native()
        for case in (*CONTROL_NAMES,"P"):
            manifest["reached"].append(case)
            manifest["unreached"].remove(case)

            def emit(label,row):
                proof=store.retain_report(f"{label}.json.gz",evidence(row,store),case=case)
                if proof not in manifest["evidence"]:
                    manifest["evidence"].append(proof)
                deadline()
                return proof

            auth=source if case=="P" else None
            bundle=observer.observe_case(case,auth,emit=emit)
            emit(f"{case}-observed", bundle)
            require(bundle["case"]==case,"Native observer returned the wrong case")
            if case=="P":
                known_source(bundle,source["archived_census"],source["selected_brep"],observer)
            result=evaluate_case(bundle,observer,emit)
            emit(f"{case}-outcome",result)
            require(result["qualified"] is True,"Scientific case did not qualify")
            if case=="P":
                manifest["qualified_edges"].extend(result["edges"])
            else:
                manifest["qualified_controls"].append(case)
        deadline()
        manifest.update(status="diagnostic-completed",local_trim_qualified=True)
    except Exception as exc:
        manifest["error"]=f"{type(exc).__name__}: {exc}"
        if getattr(exc,"evidence",None) is not None:
            try:
                manifest["partial"]=store.retain_report("partial-error.json.gz",evidence(exc.evidence,store),case="failure")
            except (TypeError,ValueError) as err:
                manifest["partial_retention_error"]=str(err)
    finally:
        DEADLINE.reset(token)
    manifest["finished_at"]=now()
    return 0 if store.finish(manifest) else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out",type=Path)
    mode.add_argument("--verify-inputs-only",action="store_true")
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--pinset-sha256",required=True)
    args=parser.parse_args()
    token=BINDING.set((args.source_commit,args.pinset_sha256))
    try:
        if args.verify_inputs_only:
            try:
                source=verify_inputs()
                print(json.dumps({**source["provenance"],"status":"inputs-verified",
                                  "eligible_final_verdict":False},sort_keys=True))
                return 0
            except Exception as exc:
                print(json.dumps({"status":"failed","mode":MODE,"source_commit":args.source_commit,
                                  "error":f"{type(exc).__name__}: {exc}","eligible_final_verdict":False}))
                return 1
        return run(args.out)
    finally:
        BINDING.reset(token)


if __name__=="__main__":
    raise SystemExit(main())
