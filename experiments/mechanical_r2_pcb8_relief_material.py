"""Native material evidence for the two preregistered PCB8 relief coupons."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
import math

from experiments import mechanical_r2_cad as cad
from experiments import mechanical_r2_docking as docking
from experiments import mechanical_r2_study as study

KEYS = ("PCB8/PCB8-tray", "dock/PCB8-post0-screw")
EPS = 1e-6
POSITIVE = 1e-7
SOLID = "TopAbs_SOLID"
BAND_Z = (138., 141.1, 143.9, 172.5, 174.2, 176.5, 180.5)
CORNER = "corner-removed-control"


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _digest(payload):
    return hashlib.sha256(payload).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def _brep(wrapped, retain):
    from build123d.persistence import serialize_shape

    payload = serialize_shape(wrapped)
    _require(payload, "Native serialization was empty")
    digest = _digest(payload)
    receipt = None
    if retain is not None:
        receipt = retain("state-" + digest + ".brep", payload)
        _require(receipt["sha256"] == digest and receipt["bytes"] == len(payload),
                 "BREP receipt does not identify the actual endpoint bytes")
    return {"sha256": digest, "bytes": len(payload), "receipt": receipt}


def _flags(shape):
    from experiments.mechanical_r2_routing_support import band_flags

    return [bool(shape.wrapped.Free()), *band_flags(shape.wrapped)]


def _state(shape, retain):
    """Sample real BREP, flags (including raw tolerances), pose and properties."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepCheck import BRepCheck_Analyzer
    from experiments.mechanical_r2_interface_probe import native_occurrences, occurrence_state
    from experiments.mechanical_r2_system_cad import properties

    w = shape.wrapped
    _require(w is not None and not w.IsNull(), "Cannot qualify a null native operand")
    before = _flags(shape)
    first = _brep(w, retain)
    counts = Counter(child.ShapeType().name for _, child in native_occurrences(w))
    dimensions = {"TopAbs_VERTEX": 0, "TopAbs_EDGE": 1, "TopAbs_WIRE": 1,
                  "TopAbs_FACE": 2, "TopAbs_SHELL": 2, SOLID: 3, "TopAbs_COMPSOLID": 3}
    dim = max((dimensions.get(kind, -1) for kind in counts), default=-1)
    valid = bool(BRepCheck_Analyzer(w).IsValid())
    shells = [bool(BRep_Tool.IsClosed_s(shell.wrapped)) for shell in shape.shells()]
    props = properties(shape) if valid and dim == 3 else None
    area = float(shape.area) if valid and dim == 2 else None
    state = {"root_type": w.ShapeType().name, "placement": occurrence_state(w),
             "shape_counts": dict(counts), "solid_count": counts.get(SOLID, 0),
             "dimension": dim, "valid": valid, "closed": bool(shells) and all(shells),
             "shells_closed": shells, "free": before[0], "flags": before,
             "sha256": first["sha256"], "brep": first, "properties": props, "area_mm2": area}
    last = _brep(w, retain)
    after = _flags(shape)
    state["observation_stable"] = before == after and first == last
    if not state["observation_stable"]:
        state.update(flags_after_observation=after, brep_after_observation=last)
    return state


def _finite_properties(p):
    from experiments.mechanical_r2_interface_probe import good_properties

    return (good_properties(p) and len(p["com_mm"]) == 3
            and len(p["bounds_mm"]) == 2 and all(len(c) == 3 for c in p["bounds_mm"])
            and all(a < b for a, b in zip(*p["bounds_mm"]))
            and len(p["central_inertia_mm5"]) == 3
            and all(len(row) == 3 and all(math.isfinite(x) for x in row)
                    for row in p["central_inertia_mm5"]))


def capture_state(owners, operands, *, retain_brep=None, retain_report=None):
    from experiments.mechanical_r2_interface_probe import native_occurrences

    _require(len(owners) == len(operands) == 2, "Expected exactly two native owners and operands")
    states = []
    for owner, operand in zip(owners, operands, strict=True):
        state = _state(operand, retain_brep)
        root = owner.wrapped
        paths = [list(path) for path, child in native_occurrences(root)
                 if child.IsSame(operand.wrapped)]
        owner_state = _state(owner, retain_brep)
        solids = owner.solids()
        state.update(owner_state=owner_state, occurrence_paths=paths,
                     owner_is_same=(len(paths) == 1 and len(solids) == 1
                                    and solids[0].wrapped.IsSame(operand.wrapped)),
                     owner_label=owner.label)
        states.append(state)
    if not _pair_ok(states):
        if retain_report is not None:
            for state in states:
                sha = _digest(_canonical(state))
                retain_report("state-" + sha + ".json.gz", state)
        raise ValueError("Unverified native owner, closed solid, properties or operand state")
    return states


def _pair_ok(states):
    return all(s["owner_is_same"] and s["observation_stable"] and s["valid"] and s["closed"]
               and s["root_type"] == SOLID and s["solid_count"] == 1
               and s["owner_state"]["valid"] and s["owner_state"]["observation_stable"]
               and s["owner_state"]["solid_count"] == 1 and _finite_properties(s["properties"])
               and _finite_properties(s["owner_state"]["properties"])
               for s in states)


class _Record:
    """Retain per-operation receipts even if later native measurements fail."""

    def __init__(self, context, name):
        self.context = context
        self.name = name
        self.data = {"operations": [], "observations": []}

    def __enter__(self):
        return self

    def __exit__(self, kind, exc, trace):
        if exc is not None:
            self.data["error"] = {"type": type(exc).__name__, "message": str(exc)}
        self.receipt = self.context.retain_report(self.name + "-material-detail.json.gz", self.data)

    def state_ref(self, state):
        sha = _digest(_canonical(state))
        receipt = self.context.retain_report("state-" + sha + ".json.gz", state)
        _require(receipt["expanded_sha256"] == sha, "Retained state bytes do not match observation")
        return {"canonical_sha256": sha, "receipt": receipt}

    def pair(self, owners, operands):
        states = capture_state(owners, operands, retain_brep=self.context.retain_brep,
                               retain_report=self.context.retain_report)
        refs = [self.state_ref(s) for s in states]
        self.data["observations"].append({"pair": refs})
        return states, refs

    def sample(self, shape):
        state = _state(shape, self.context.retain_brep)
        ref = self.state_ref(state)
        return state, ref

    def operation(self, name, mode, left, *tools):
        import build123d as b
        from experiments.mechanical_r2_boolean import raw

        subjects = (left, *tools)
        row = {"name": name, "operation": mode, "completed": False, "before": [], "after": []}
        self.data["operations"].append(row)
        try:
            for obj in subjects:
                state, ref = self.sample(obj)
                row["before"].append(ref)
                _require(state["observation_stable"] and state["valid"], "Invalid Boolean operand")
            raw_result = raw(mode, *subjects)
            row["completed"] = True
            row["raw_brep"] = _brep(raw_result, self.context.retain_brep)
            result = b.Compound.cast(raw_result)
            info, ref = self.sample(result)
            _require(info["brep"] == row["raw_brep"], "Casting changed the native result BREP")
            row["result"] = ref
            row.update(valid=info["valid"], dimension=info["dimension"],
                       shape_counts=info["shape_counts"], root_type=info["root_type"],
                       brep=info["brep"], volume_mm3=(info["properties"]["volume_mm3"]
                       if info["properties"] is not None else None))
            _require(info["valid"] and info["observation_stable"], "Invalid or mutated Boolean result")
            if info["dimension"] == 3:
                _require(_finite_properties(info["properties"]) and info["closed"],
                         "Non-coherent or open volumetric Boolean result")
            return result, row
        except Exception as exc:
            row["error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            for obj in subjects:
                state, ref = self.sample(obj)
                row["after"].append(ref)
            _require(row["before"] == row["after"], "Boolean changed an endpoint or snapshot failed")


def _strict_frozen(actual, frozen):
    from experiments.mechanical_r2_pair_local_probe import compare_properties

    comparison = compare_properties(actual, frozen)
    return comparison, comparison["strict_edge"] and comparison["inertia_matches"]


class _BuiltOwners(tuple):
    """Retain real constructor owners and the sampled identity of this independent build."""

    def __new__(cls, owners, arm, snapshots, receipt):
        pair = super().__new__(cls, owners)
        pair.arm = arm
        pair.snapshot_digests = tuple(ref["canonical_sha256"] for ref in snapshots)
        pair.build_receipt = receipt
        return pair


def _built_pair(record, owners, operands, arm):
    _require(isinstance(owners, _BuiltOwners) and owners.arm == arm, "Wrong native build lineage")
    states, refs = record.pair(owners, operands)
    _require(tuple(r["canonical_sha256"] for r in refs) == owners.snapshot_digests,
             "Native pair differs from its own actual initial build")
    record.data.setdefault("build_receipts", {})[arm] = owners.build_receipt
    return states, refs


def build_pair(context, arm):
    from experiments.mechanical_r2_interface_probe import residual

    _require(arm in ("nominal", "adverse"), "Unknown PCB8 arm")
    source = context.design
    design = deepcopy(dict(source))
    tray = design["instances"][KEYS[0]]
    original = len(tray["cuts"])
    _require(original == 21 and not any(set(row["pair"]) == set(KEYS) for row in design["contacts"]),
             "Original tray recipe or pair allowances differ")
    mounts = [m for m in design["mounts"] if m["screw"] == KEYS[1]]
    _require(len(mounts) == 1 and mounts[0]["axis_mm"] == [31, 190.75], "Wrong dock post datum")
    diameter = 6. if arm == "nominal" else 5.
    if arm == "nominal":
        docking.apply_pcb8_head_relief(design)
    else:
        study.cut(tray, cad.round_at(31., 190.75, 137.8, diameter, 143.9 - 137.8))
    _require(len(tray["cuts"]) == original + 1, "A single cut is required")
    appended = tray["cuts"].pop()
    baseline_digest = _digest(_canonical(source))
    _require(_digest(_canonical(design)) == baseline_digest,
             "A change outside the single new cut prevents baseline recovery")
    _require(tray["xyz"] == [6, 136.25, 138] and set(appended) == {"kind", "xyz", "size"}
             and appended["kind"] == "cylinder"
             and all(abs(a - b) < 1e-12 for a, b in zip(appended["size"], [diameter, diameter, 6.1], strict=True))
             and all(abs(a + origin - expected) < 1e-12 for a, origin, expected in
                     zip(appended["xyz"], tray["xyz"], [31 - diameter/2, 190.75 - diameter/2, 137.8],
                         strict=True)), "New cut differs from the specified corner relief")
    tray["cuts"].append(appended)
    with _Record(context, arm + "-build") as record:
        record.data.update(arm=arm, cut=appended, baseline_digest=baseline_digest,
                           successor_digest=_digest(_canonical(design)))
        owners = tuple(cad.native(design["instances"][k]) for k in KEYS)
        _require(all(len(o.solids()) == 1 and o.label == k for o, k in zip(owners, KEYS)),
                 "Expected original owners with exactly one solid occurrence")
        operands = tuple(o.solids()[0] for o in owners)
        states, refs = record.pair(owners, operands)
        for key, state in zip(KEYS, states, strict=True):
            frozen = context.packet_properties[key]
            actual = state["properties"]
            match, strict = _strict_frozen(actual, frozen)
            record.data[key] = {"archived": frozen, "strict_comparison": match}
            if key == KEYS[0] and arm == "nominal":
                dif = residual(actual, frozen)
                loss = frozen["volume_mm3"] - actual["volume_mm3"]
                record.data[key].update(measured_loss_mm3=loss, residual=dif)
                _require(all(v < .002 for v in dif["bounds_mm"]) and
                         abs(loss - context.expected_loss_mm3) <= context.delta_tolerance_mm3,
                         "Nominal tray bounds or volume loss differs from the frozen comparison")
            else:
                _require(strict, "Unchanged screw or adverse tray differs from strict frozen properties")
    return _BuiltOwners(owners, arm, refs, record.receipt), operands


def _box(xyz, size):
    return cad.native(cad.primitive(xyz, size))


def _empty(row):
    return (row["completed"] and row["valid"] and row["dimension"] == -1
            and row["shape_counts"] == {"TopAbs_COMPOUND": 1})


def _solid_volume(row, expected, tol=EPS):
    return (row["completed"] and row["valid"] and row["dimension"] == 3
            and row["shape_counts"].get(SOLID) == 1 and math.isfinite(row["volume_mm3"])
            and abs(row["volume_mm3"] - expected) <= tol and row["volume_mm3"] > POSITIVE)


def _expected_band(record, arm, i, z0, z1):
    """Independent square-section oracle reconstructed from released dimensions."""
    base = _box([22., 193.25, z0], [8., 8., z1 - z0])
    cutter = None
    height = z1 - z0 + 2.
    if i == 0:
        cutter = _box([26.1, 182.45, z0 - 1.], [41.8, 13.2, height])
    elif i == 1 and arm == "nominal":
        cutter = cad.native(cad.round_at(31., 190.75, z0 - 1., 6., height))
    elif i in (3, 5):
        cutter = cad.native(cad.round_at(26., 197.25, z0 - 1., 3.6, height))
    elif i == 4:
        # Rectangular nut pocket contains the entire shaft section in this band.
        cutter = _box([21.9, 194.65, z0 - 1.], [7.2, 5.2, height])
    if cutter is None:
        return base
    expected, _ = record.operation(f"band-{i}-oracle", "cut", base, cutter)
    return expected


def _prism(record, shape, z0, z1, expected_area, label):
    """Check *every* native side surface and vertex of the whole clipped band."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    info, before = record.sample(shape)
    detail = {"label": label, "before": before, "faces": [], "vertices_z_mm": []}
    record.data["observations"].append(detail)
    caps = [[], []]
    areas = [0., 0.]
    try:
        _require(info["valid"] and info["closed"] and info["solid_count"] == 1 and
                 info["observation_stable"], "Tower band has no single closed solid")
        for vertex in shape.vertices():
            z = float(vertex.Z)
            detail["vertices_z_mm"].append(z)
            _require(min(abs(z - z0), abs(z - z1)) <= EPS, "Unaccounted native axial event")
        _require(detail["vertices_z_mm"], "No band vertices")
        for face in shape.faces():
            surface = BRepAdaptor_Surface(face.wrapped, True)
            kind = surface.GetType().name
            row = {"type": kind}
            detail["faces"].append(row)
            if kind == "GeomAbs_Plane":
                plane = surface.Plane()
                v = plane.Axis().Direction()
                row["axis"] = [v.X(), v.Y(), v.Z()]
                if v.Z() == 0.:
                    continue
                _require(v.X() == 0. and v.Y() == 0., "Inclined section plane")
                z = float(plane.Location().Z())
                side = 0 if abs(z - z0) < abs(z - z1) else 1
                _require(abs(z - (z0, z1)[side]) <= EPS, "Unexpected horizontal section face")
                area = float(face.area)
                _require(math.isfinite(area) and area > 0., "Invalid end-face area")
                row.update(z_mm=z, area_mm2=area)
                caps[side].append(face)
                areas[side] += area
            elif kind == "GeomAbs_Cylinder":
                cylinder = surface.Cylinder()
                v = cylinder.Axis().Direction()
                row.update(axis=[v.X(), v.Y(), v.Z()], radius_mm=float(cylinder.Radius()))
                _require(v.X() == v.Y() == 0. and row["radius_mm"] > 0.,
                         "Non-axial cylindrical section")
            else:
                raise ValueError("Unsupported nonprismatic native side surface: " + str(kind))
        detail["cap_areas_mm2"] = areas
        _require(all(caps) and all(abs(a - expected_area) * (z1 - z0) <= EPS for a in areas),
                 "Complete planar end-cap areas disagree with independent prismatic section")
        return caps
    finally:
        _, after = record.sample(shape)
        detail["after"] = after
        _require(before == after, "Topology inspection changed the band")


def _bands(record, arm, tray, frozen_bands, selected):
    expected_z = [[lo, hi] for lo, hi in zip(BAND_Z, BAND_Z[1:])]
    _require(selected == expected_z and [row["z"] for row in frozen_bands] == expected_z,
             "Missing, reordered or extra selected tower bands")
    result = []
    last_top = None
    last_area = None
    for i, spec in enumerate(frozen_bands):
        z0, z1 = spec["z"]
        expected_volume = spec[arm + "_volume_mm3"]
        expected_area = spec[arm + "_area_mm2"]
        box = _box([22., 193.25, z0], [8., 8., z1 - z0])
        clipped, actual_row = record.operation(f"band-{i}-entire-tray-intersection", "common", tray, box)
        _require(_solid_volume(actual_row, expected_volume), "Complete band volume differs")
        expected = _expected_band(record, arm, i, z0, z1)
        _, missing = record.operation(f"band-{i}-missing-material", "cut", expected, clipped)
        _, extra = record.operation(f"band-{i}-extra-material", "cut", clipped, expected)
        _require(_empty(missing) and _empty(extra), "Complete directed band footprints differ")
        lower, top = _prism(record, clipped, z0, z1, expected_area, f"band-{i}-topology")
        transition = []
        if last_top is not None:
            # The adjacent released cross sections are nested at each of the five joins.
            # Actual end faces can be split. Cut all neighboring real cap faces at once.
            smaller, larger = (last_top, lower) if last_area <= expected_area else (lower, last_top)
            for j, face in enumerate(smaller):
                _, gap = record.operation(f"transition-{i}-{j}-uncovered-cap", "cut", face, *larger)
                _require(_empty(gap), "Adjacent measured bands do not cover the common footprint")
                transition.append(gap["name"])
            _require(transition, "Band transition had no measurable cap")
        result.append({"z_mm": [z0, z1], "pass": True, "actual_volume_mm3": actual_row["volume_mm3"],
                       "expected_area_mm2": expected_area, "transition_operations": transition,
                       "oracle_directed_operations": [missing["name"], extra["name"]]})
        last_top, last_area = top, expected_area
    return result


def _probe(record, body, spec, solid, prefix):
    name = spec["id"]
    box = _box(spec["xyz"], spec["size"])
    _, common = record.operation(prefix + name + "-common", "common", body, box)
    row = {"id": name, "expected_volume_mm3": spec["volume_mm3"], "expected_material": solid,
           "native_common": common["name"]}
    if solid:
        _require(_solid_volume(common, spec["volume_mm3"]), "Incomplete probe volume: " + name)
        _, missing = record.operation(prefix + name + "-missing", "cut", box, body)
        _require(_empty(missing), "Native containment failed: " + name)
        row["native_missing"] = missing["name"]
    else:
        _require(_empty(common), "Interior void probe has material: " + name)
    row["pass"] = True
    return row


def verify_protected_witnesses(context, owners, operands, *, arm):
    _require(arm in ("nominal", "adverse"), "Unknown PCB8 arm")
    evidence = context.witness_data
    selected = context.selected_by_arm[arm]
    specs = evidence["protected_tray_probes"]
    ids = [spec["id"] for spec in specs]
    _require(len(ids) == len(set(ids)) == 13 and selected["tray_probes"] == ids
             and selected["screw_contains"] == CORNER, "Incorrect protected-witness membership")
    with _Record(context, arm + "-protected") as record:
        _, before = _built_pair(record, owners, operands, arm)
        try:
            bands = _bands(record, arm, operands[0], evidence["tray"]["bands"], selected["tower_bands_z_mm"])
            probes = []
            for spec in specs:
                expectation = spec["case_state"]
                if spec["id"] == CORNER:
                    solid = arm == "adverse"
                elif expectation == "full material in both native trays":
                    solid = True
                elif expectation == "void in both native trays":
                    solid = False
                else:
                    raise ValueError("Unknown frozen material probe interpretation")
                probes.append(_probe(record, operands[0], spec, solid, "tray-"))
            corner = next(spec for spec in specs if spec["id"] == CORNER)
            screw = _probe(record, operands[1], corner, True, "screw-")
        finally:
            _, after = record.pair(owners, operands)
            _require(before == after, "Protected measurements changed native pair or owner")
        summary = {"pass": True, "arm": arm, "source_sha256": context.witness_contract_sha256,
                   "tier": context.witness_tier, "tray_probes": probes, "tower_bands": bands,
                   "screw_contains": screw, "external_bearings": []}
        record.data["summary"] = summary
    return {**summary, "native_detail": record.receipt}


def verify_arm_delta(context, nominal_pair, adverse_pair):
    with _Record(context, "whole-tray-delta") as record:
        nominal, nb = _built_pair(record, *nominal_pair, "nominal")
        adverse, ab = _built_pair(record, *adverse_pair, "adverse")
        n, a = nominal_pair[1][0], adverse_pair[1][0]
        try:
            for nominal_body, adverse_body in zip(nominal_pair[1], adverse_pair[1], strict=True):
                _require(not nominal_body.wrapped.IsPartner(adverse_body.wrapped),
                         "Two arms share a native operand TShape")
            for key, state in zip(KEYS, adverse, strict=True):
                comparison, matches = _strict_frozen(state["properties"], context.packet_properties[key])
                record.data[key] = comparison
                _require(matches, "Adverse reference fails strict frozen properties: " + key)
            _require(_strict_frozen(nominal[1]["properties"], context.packet_properties[KEYS[1]])[1],
                     "Nominal comparison screw drifted")
            _, added = record.operation("nominal-minus-adverse", "cut", n, a)
            lost, loss = record.operation("adverse-minus-nominal", "cut", a, n)
            _require(_empty(added) and _solid_volume(loss, context.expected_loss_mm3,
                                                     context.delta_tolerance_mm3),
                     "Whole-tray directed difference or volume disagrees")
            box = _box(context.loss_box["lower_mm"], context.loss_box["size_mm"])
            _, outside = record.operation("lost-material-outside-intended-box", "cut", lost, box)
            _require(_empty(outside), "Nominal relief removed material outside its prescribed corner")
        finally:
            _, na = record.pair(*nominal_pair)
            _, aa = record.pair(*adverse_pair)
            _require(na == nb and aa == ab, "Delta measurements changed native owners or operands")
        summary = {"pass": True, "source_sha256": context.scope_sha256, "tier": context.delta_tier,
                   "adverse_matches_frozen": True, "loss_box": context.loss_box,
                   "nominal_additions": added, "loss_outside_box": outside, "loss": loss}
        record.data["summary"] = summary
    return {**summary, "native_detail": record.receipt}
