"""Native observations for the two archived PCB8 band-0 owners (experiment 069).

All coordinates are installed-world millimetres. The collector owns evidence storage
and scientific qualification. No project assembly or historical producer is imported.
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
import base64

from build123d.persistence import deserialize_shape, serialize_shape
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_IN, TopAbs_FORWARD, TopAbs_REVERSED
from OCP.TopoDS import TopoDS, TopoDS_Iterator
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Vec


ARCHIVES = {
    "3ee83cee32f3dc9b19154035d57d5680ca0bf1c0b681e97bf4f6508d6eb880af":
        ("P", "band-0-entire-tray-intersection"),
    "33c04f46eb24169e72a038d07d7985f711db082071ca2167f9dce98b9ad7ef34":
        ("O", "band-0-oracle"),
}
PROFILE = "foot-C20-window"
INTERVALS = ((138., 141.), (141., 141.1))
L_XY = ((22., 193.25), (26.1, 193.25), (26.1, 195.65),
        (30., 195.65), (30., 201.25), (22., 201.25))
DIMENSIONS = {"TopAbs_VERTEX": 0, "TopAbs_EDGE": 1, "TopAbs_WIRE": 1,
              "TopAbs_FACE": 2, "TopAbs_SHELL": 2, "TopAbs_SOLID": 3, "TopAbs_COMPSOLID": 3}
FLAGS = ("Modified", "Checked", "Orientable", "Closed", "Infinite", "Convex", "Locked")
TOLERANCED = ("TopAbs_VERTEX", "TopAbs_EDGE", "TopAbs_FACE")


@dataclass(frozen=True, eq=False)
class Handle:
    role: str
    name: str
    shape: object
    root: object
    path: tuple


def _root(role, shape, name=None):
    return Handle(role, name or role, shape, shape, ())


def is_same(left, right):
    return bool(left.shape.IsSame(right.shape))


def decode(brep):
    role, name = ARCHIVES[sha256(brep).hexdigest()]
    native = deserialize_shape(brep)
    if native.IsNull() or native.ShapeType().name != "TopAbs_COMPOUND":
        raise ValueError("Decoded archive root is not its native Compound")
    return _root(role, native, name)


def _children(shape):
    iterator = TopoDS_Iterator(shape, True, True)
    while iterator.More():
        yield iterator.Value()
        iterator.Next()


def _walk(shape, path=()):
    yield path, shape
    for index, child in enumerate(_children(shape)):
        yield from _walk(child, (*path, index))


def _pose(shape):
    transform = shape.Location().Transformation()
    return {"shape_type": shape.ShapeType().name, "orientation": str(shape.Orientation()),
            "transform": [[transform.Value(i, j) for j in range(1, 5)] for i in range(1, 4)]}


def _flags(nodes):
    # Preserve the 068 DFS flag order and raw (unfloored) tolerance representation.
    rows = [bool(nodes[0][1].Free())]
    for path, shape in nodes:
        names = (*FLAGS, "Free") if path else FLAGS
        row = [bool(getattr(shape, name)()) for name in names]
        if shape.ShapeType().name in TOLERANCED:
            tolerance = float(shape.TShape().Tolerance())
            if not isfinite(tolerance) or tolerance < 0:
                raise ValueError("Invalid native tolerance")
            row.append(tolerance.hex())
        rows.append(row)
    return rows


def _xyz(point):
    return [float(point.X()), float(point.Y()), float(point.Z())]


def _measure(shape, mode):
    prop = GProp_GProps()
    getattr(BRepGProp, mode + "Properties_s")(shape, prop)
    return prop


def _props(shape, valid):
    prop = _measure(shape, "Volume")
    tensor = prop.MatrixOfInertia()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, True)
    return {"volume_mm3": prop.Mass(), "com_mm": _xyz(prop.CentreOfMass()),
            "central_inertia_mm5": [[tensor.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)],
            "bounds_mm": [_xyz(box.CornerMin()), _xyz(box.CornerMax())], "valid": valid}


def _error(exc):
    return {"type": type(exc).__name__, "message": str(exc)}


def _bytes(shape):
    raw = serialize_shape(shape)
    if not isinstance(raw, bytes) or not raw:
        raise ValueError("Native serialization did not return nonempty BREP bytes")
    return raw


def snapshot(handle):
    shape = handle.shape
    nodes = list(_walk(shape))
    flags = _flags(nodes)
    poses = [{"path": list(path), **_pose(node)} for path, node in nodes]
    raw = _bytes(shape)
    digest = sha256(raw).hexdigest()
    state = {"sha256": digest, "brep": {"bytes": len(raw), "sha256": digest, "receipt": None},
             "observation_stable": False, "owner": handle.name, "owner_role": handle.role,
             "occurrence_path": [handle.role, *handle.path]}
    try:
        state["occurrences"] = poses
        counts = Counter(child.ShapeType().name for _, child in nodes)
        dimension = max(DIMENSIONS.get(kind, -1) for kind in counts)
        valid = bool(BRepCheck_Analyzer(shape).IsValid())
        shells = [bool(BRep_Tool.IsClosed_s(s)) for _, s in nodes if s.ShapeType().name == "TopAbs_SHELL"]
        state.update(root_type=shape.ShapeType().name, placement=_pose(shape), shape_counts=dict(counts),
                     solid_count=counts["TopAbs_SOLID"], dimension=dimension, valid=valid,
                     closed=bool(shells) and all(shells), shells_closed=shells, free=flags[0], flags=flags,
                     properties=_props(shape, valid) if valid and dimension == 3 else None,
                     area_mm2=_measure(shape, "Surface").Mass() if valid and dimension == 2 else None)
        after_raw = _bytes(shape)
        after_nodes = list(_walk(shape))
        after_flags = _flags(after_nodes)
        after_poses = [{"path": list(path), **_pose(node)} for path, node in after_nodes]
        state["observation_stable"] = flags == after_flags and raw == after_raw and poses == after_poses
        if not state["observation_stable"]:
            state.update(flags_after_observation=after_flags, occurrences_after_observation=after_poses,
                         brep_after_observation_base64=base64.b64encode(after_raw).decode("ascii"))
    except Exception as exc:
        state["error"] = _error(exc)
    return state, raw


def _endpoint(handle):
    try:
        state, raw = snapshot(handle)
        return {"state": state, "brep": raw}
    except Exception as exc:
        return {"error": _error(exc)}


def _identities(nodes, role):
    """Group by native IsSame in world placement, with separate signed occurrence paths."""
    representatives = {}
    by_path = {}
    for path, shape in nodes:
        kind = shape.ShapeType().name
        entries = representatives.setdefault(kind, [])
        match = next((key for other, key in entries if shape.IsSame(other)), None)
        if match is None:
            match = f"{role}/{kind}/{len(entries)}"
            entries.append((shape, match))
        by_path[path] = match
    return by_path


def _signed(shape):
    if shape.Orientation() == TopAbs_FORWARD:
        return 1
    if shape.Orientation() == TopAbs_REVERSED:
        return -1
    raise ValueError("Boundary occurrence has neither forward nor reversed orientation")


def _interior(surface, face):
    u0, u1 = surface.FirstUParameter(), surface.LastUParameter()
    v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
    if not all(map(isfinite, (u0, u1, v0, v1))):
        raise ValueError("Surface has no finite restricted UV domain")
    for fu in (.5, .25, .75, .125, .875):
        for fv in (.5, .25, .75, .125, .875):
            u, v = u0 + fu * (u1 - u0), v0 + fv * (v1 - v0)
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() != TopAbs_IN:
                continue
            point, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
            surface.D1(u, v, point, du, dv)
            normal = du.Crossed(dv)
            if normal.Magnitude() > 0.:
                return [u, v], _xyz(point), _xyz(normal.Normalized())
    raise ValueError("Could not observe a regular interior UV point on the trimmed face")


def _edge(edge, vertex_ids):
    curve = BRepAdaptor_Curve(TopoDS.Edge(edge))
    ends = sorted(vertex_ids)
    if len(ends) != 2:
        raise ValueError("Scoped edge lacks two vertex occurrences")
    return {"endpoints": ends, "curve_type": curve.GetType().name,
            "length_mm": _measure(edge, "Linear").Mass(),
            "degenerated": bool(BRep_Tool.Degenerated_s(TopoDS.Edge(edge))),
            "parameter_range": [curve.FirstParameter(), curve.LastParameter()],
            "curve_endpoints_mm": [_xyz(curve.Value(t)) for t in
                                   (curve.FirstParameter(), curve.LastParameter())]}

def _wire(path, nodes, groups, vertices):
    """Recover the actual oriented trim using native endpoint incidences."""
    uses = []
    for i, edge in enumerate(_children(nodes[path])):
        ep = (*path, i)
        if edge.ShapeType().name != "TopAbs_EDGE":
            raise ValueError("Unexpected non-edge child of a wire")
        endpoints = [(groups[(*ep, j)], _signed(vertex)) for j, vertex in enumerate(_children(edge))]
        starts = [v for v, sign in endpoints if sign == 1]
        ends = [v for v, sign in endpoints if sign == -1]
        if len(starts) != 1 or len(ends) != 1 or starts == ends:
            raise ValueError("Unresolved or degenerate oriented edge endpoints")
        a, b = starts[0], ends[0]
        uses.append({"edge": groups[ep], "path": list(ep), "start": a, "end": b,
                     "direction": 1 if a < b else -1, "orientation": edge.Orientation().name})
    if not uses:
        raise ValueError("No coedge uses on wire")
    outgoing = {row["start"]: row for row in uses}
    if len(outgoing) != len(uses):
        raise ValueError("Ambiguous outgoing coedge in a trim loop")
    ordered = []
    current = uses[0]["start"]
    while current in outgoing:
        row = outgoing.pop(current)
        ordered.append(row)
        current = row["end"]
    if outgoing or current != ordered[0]["start"]:
        raise ValueError("Trim coedges do not form one closed cycle")
    ids = [row["start"] for row in ordered]
    return {"path": list(path), "identity": groups[path], "placement": _pose(nodes[path]),
            "vertex_ids": ids, "xyz_mm": [vertices[k] for k in ids], "edge_uses": ordered}


def _face(owner, path, nodes, groups, vertices):
    native = TopoDS.Face(nodes[path])
    outer_wire = BRepTools.OuterWire_s(native)
    loops = []
    for i, child in enumerate(_children(native)):
        if child.ShapeType().name != "TopAbs_WIRE":
            raise ValueError("Unexpected non-wire child of a face")
        wire = _wire((*path, i), nodes, groups, vertices)
        wire["outer"] = bool(child.IsSame(outer_wire))
        loops.append(wire)
    outers = [loop for loop in loops if loop["outer"]]
    if len(outers) != 1:
        raise ValueError("Native face does not identify exactly one outer trim")
    surface = BRepAdaptor_Surface(native, True)
    uv, xyz, normal = _interior(surface, native)
    sense = _signed(native)
    oriented = [v * sense for v in normal]
    all_xyz = [pt for loop in loops for pt in loop["xyz_mm"]]
    bounds = [list(map(min, zip(*all_xyz))), list(map(max, zip(*all_xyz)))]
    kind = surface.GetType().name
    pose = _pose(native)
    row = {"id": owner.role + "/face/" + (".".join(map(str, path)) or "root"),
           "identity": groups[path], "handle": Handle(owner.role, owner.name, native, owner.root, path),
           "owner": owner.role, "path": [owner.role, *path], "surface_type": kind, "placement": pose,
           "orientation": native.Orientation().name, "regular_uv": uv, "regular_xyz_mm": xyz,
           "geometric_normal": normal, "outward_normal": oriented, "wires": loops,
           "outer_loop_xyz_mm": outers[0]["xyz_mm"],
           "inner_loops_xyz_mm": [loop["xyz_mm"] for loop in loops if not loop["outer"]],
           "vertex_ids": [v for loop in loops for v in loop["vertex_ids"]],
           "edge_uses": [edge for loop in loops for edge in loop["edge_uses"]],
           "bounds_mm": bounds, "z_span_mm": [bounds[0][2], bounds[1][2]],
           "valid": bool(BRepCheck_Analyzer(native).IsValid()),
           "area_mm2": _measure(native, "Surface").Mass()}
    if kind == "GeomAbs_Plane":
        plane = surface.Plane()
        loc = _xyz(plane.Location())
        row.update(surface_origin_mm=loc, surface_axis=_xyz(plane.Axis().Direction()),
                   surface_x_dir=_xyz(plane.XAxis().Direction()), surface_y_dir=_xyz(plane.YAxis().Direction()),
                   plane_offset_mm=sum(a * b for a, b in zip(oriented, loc)))
        if oriented[:2] == [0., 0.] and abs(oriented[2]) == 1.:
            row["plane_z_mm"] = loc[2]
    elif kind == "GeomAbs_Cylinder":
        cyl = surface.Cylinder()
        row.update(surface_origin_mm=_xyz(cyl.Location()), surface_axis=_xyz(cyl.Axis().Direction()),
                   radius_mm=cyl.Radius())
    return row


def census(handle):
    before = _endpoint(handle)
    report = {"name": handle.name, "owner": handle.role, "before": before, "errors": [],
              "occurrences": [], "vertices": {}, "edges": {}, "faces": []}
    current_path = ()
    try:
        items = list(_walk(handle.shape))
        nodes = dict(items)
        groups = _identities(items, handle.role)
        for current_path, shape in items:
            kind = shape.ShapeType().name
            key = groups[current_path]
            entry = {"path": [handle.role, *current_path], "identity": key, **_pose(shape)}
            report["occurrences"].append(entry)
            if kind == "TopAbs_VERTEX":
                point = _xyz(BRep_Tool.Pnt_s(TopoDS.Vertex(shape)))
                entry["xyz_mm"] = point
                report["vertices"][key] = point
            elif kind == "TopAbs_EDGE" and key not in report["edges"]:
                endpoints = [groups[(*current_path, i)] for i, _ in enumerate(_children(shape))]
                report["edges"][key] = _edge(shape, endpoints)
        for current_path, shape in items:
            if shape.ShapeType().name == "TopAbs_FACE":
                try:
                    report["faces"].append(_face(handle, current_path, nodes, groups, report["vertices"]))
                except Exception as exc:
                    report["errors"].append({"path": [handle.role, *current_path], **_error(exc)})
    except Exception as exc:
        report["errors"].append({"path": [handle.role, *current_path], **_error(exc)})
    report["vertices_xyz_mm"] = list(report["vertices"].values())
    report["after"] = _endpoint(handle)
    return report


def _polygon(xy, z):
    polygon = BRepBuilderAPI_MakePolygon()
    for x, y in xy:
        polygon.Add(gp_Pnt(x, y, z))
    polygon.Close()
    if not polygon.IsDone():
        raise ValueError("Could not construct the independent closed polygon")
    plane = gp_Pln(gp_Pnt(0., 0., z), gp_Dir(0., 0., 1.))
    maker = BRepBuilderAPI_MakeFace(plane, polygon.Wire(), True)
    if not maker.IsDone():
        raise ValueError("Could not construct the independent planar face")
    return maker.Face()


def _independent_face(role, xy, clockwise=False):
    # The source loop has fixed XY winding; the upper control genuinely faces -Z.
    shape = _polygon(xy, 141.)
    if clockwise:
        shape = shape.Reversed()
    body = _root(role, shape)
    report = census(body)
    before = report["before"]
    if (report["errors"] or len(report["faces"]) != 1 or before != report["after"]
            or before.get("state", {}).get("observation_stable") is not True
            or before["state"].get("valid") is not True):
        raise _PartialObservation("Independent planar-face census failed", report)
    row = report["faces"][0].copy()
    # Avoid cyclic records; this report's original row does not own the report.
    row["construction_census"] = report
    return row


class _PartialObservation(ValueError):
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


def build_face_controls():
    ranges = {"positive_tiled": ((0., 1.), (1., 2.)), "negative_partial": ((0., 1.),),
              "negative_shift": ((.25, 1.25), (1.25, 2.25)),
              "negative_overlap": ((0., 1.25), (1., 2.))}
    results = {}
    for name, spans in ranges.items():
        sets = results[name] = {}
        for side, strips in (("L", ((0., 2.),)), ("U", spans), ("R", ((0., 2.),))):
            sets[side] = []
            for index, (x0, x1) in enumerate(strips):
                loop = ((x0, 0.), (x1, 0.), (x1, 2.), (x0, 2.))
                try:
                    sets[side].append(_independent_face(f"{name}/{side}/{index}", loop, side == "U"))
                except Exception as exc:
                    raise _PartialObservation("Control face construction failed",
                                              {"controls": results, "error": _error(exc),
                                               "partial": getattr(exc, "evidence", None)}) from exc
    return results


def _raw_query(method, left, tools):
    algorithm = {"cut": BRepAlgoAPI_Cut, "common": BRepAlgoAPI_Common}[method]()
    args = List_TopoDS_Shape()
    args.Append(left.shape)
    operands = List_TopoDS_Shape()
    for item in tools:
        operands.Append(item.shape)
    algorithm.SetNonDestructive(True)
    algorithm.SetRunParallel(False)
    algorithm.SetArguments(args)
    algorithm.SetTools(operands)
    algorithm.Build()
    done = bool(algorithm.IsDone())
    native = algorithm.Shape()
    if native.IsNull():
        return None, {"completed": done, "valid": False, "brep": None, "error": "null native result"}
    raw = _bytes(native)
    result = {"completed": done, "brep": raw, "fingerprint": sha256(raw).hexdigest()}
    return native, result


def _query(method, left, tools, role):
    result = {"completed": False, "valid": False, "brep": None}
    output = None
    try:
        native, result = _raw_query(method, left, tools)
        if native is not None:
            output = _root(role, native)
            state, raw = snapshot(output)
            result["state"] = state
            if raw != result["brep"]:
                result["snapshot_brep"] = raw
                raise ValueError("Raw result and observed result serializations differ")
            result.update(valid=state["valid"], dimension=state["dimension"], closed=state["closed"],
                          shape_counts=state["shape_counts"], area_mm2=state["area_mm2"] or 0.,
                          volume_mm3=(state["properties"] or {}).get("volume_mm3"))
            if not state["observation_stable"]:
                raise ValueError("Native result observation was unstable")
    except Exception as exc:
        result.update(valid=False, error=_error(exc))
    return output, result


def cut_faces(handle, targets):
    if not targets:
        raise ValueError("Face difference requires a complete nonempty target set")
    return _query("cut", handle, targets, "face-cut-result")[1]


def common_faces(left, right):
    return _query("common", left, (right,), "face-common-result")[1]

def owns_occurrence(owner, occurrence):
    if owner.role != occurrence.role or not owner.shape.IsSame(occurrence.root):
        return False
    item = owner.shape
    for index in occurrence.path:
        children = list(_children(item))
        if not 0 <= index < len(children):
            return False
        item = children[index]
    return bool(item.IsEqual(occurrence.shape))


def _ticket(handle, interval, source):
    state, raw = snapshot(handle)
    return {"role": handle.role, "owner": handle.name, "handle": handle,
            "path": [handle.role], "identity": f"{handle.role}/{handle.shape.ShapeType().name}/0",
            "source": source, "interval": interval, "state": state, "brep": raw,
            "brep_sha256": sha256(raw).hexdigest()}


def _body_event(event_id, method, left, right, role, emit, receipts):
    handles = (left, right)
    row = {"id": event_id, "method": method, "args": (left.role, right.role),
           "before": [_endpoint(h) for h in handles], "result": None}
    output = None
    try:
        if not all(s.get("state", {}).get("valid") and s["state"]["observation_stable"]
                   for s in row["before"]):
            raise ValueError("Cannot start a Boolean with failed endpoint observations")
        output, row["result"] = _query(method, left, (right,), role)
    except Exception as exc:
        row["error"] = _error(exc)
    finally:
        row["after"] = [_endpoint(h) for h in handles]
        receipts.append(emit(row))
    if (row.get("error") or output is None or not row["result"].get("completed")
            or not row["result"].get("valid") or row["before"] != row["after"]):
        raise ValueError(f"Unresolved or mutated native operation {event_id}")
    return output


def _endsets(report, interval):
    result = {}
    for side, z in zip(("bottom", "top"), interval):
        # Extraction only. Collector independently checks completeness, orientation,
        # loops, support, admissibility and areas against every owned face.
        result[f"{report['owner']}.{side}"] = [
            f for f in report["faces"] if "plane_z_mm" in f and abs(f["plane_z_mm"] - z) <= 1e-6]
    return result


def build_leaves(clip, oracle, profile, intervals, *, emit):
    limits = tuple(tuple(v) for v in intervals)
    if profile != PROFILE or limits != INTERVALS or (clip.role, oracle.role) != ("P", "O"):
        raise ValueError("Unknown parent, fixed profile or axial interval")
    if is_same(clip, oracle):
        raise ValueError("The two archived parents alias one native shape")
    full_interval = (138., 141.1)
    receipts, tickets, censuses, caps = [], {}, {}, {}
    for parent in (clip, oracle):
        tickets[parent.role] = _ticket(parent, full_interval, parent.name)
    _body_event("parent.clip-minus-oracle", "cut", clip, oracle, "parent.missing", emit, receipts)
    _body_event("parent.oracle-minus-clip", "cut", oracle, clip, "parent.extra", emit, receipts)
    try:
        for side, (z0, z1) in zip(("lo", "hi"), INTERVALS):
            height = z1 - z0
            w = _root("W" + side, BRepPrimAPI_MakeBox(gp_Pnt(22., 193.25, z0), 8., 8., height).Shape())
            base = _polygon(L_XY, z0)
            expected = _root("E" + side, BRepPrimAPI_MakePrism(base, gp_Vec(0., 0., height)).Shape())
            tickets[w.role] = _ticket(w, (z0, z1), "window")
            tickets[expected.role] = {**_ticket(expected, (z0, z1), "hexagon-extrusion"),
                                      "profile_xy_mm": L_XY}
            actual = _body_event(side + ".actual", "common", clip, w, "A" + side, emit, receipts)
            tickets[actual.role] = _ticket(actual, (z0, z1), side + ".actual")
            _body_event(side + ".missing", "cut", expected, actual, side + ".missing", emit, receipts)
            _body_event(side + ".extra", "cut", actual, expected, side + ".extra", emit, receipts)
        for role in ("P", "O", "Alo", "Ahi"):
            ticket = tickets[role]
            report = censuses[role] = census(ticket["handle"])
            if role != "O":
                caps.update(_endsets(report, ticket["interval"]))
        reference = _independent_face("R", L_XY)
        reference["source"] = "independent-frozen-hexagon"
        return {"profile": profile, "intervals": limits, "tickets": tickets, "censuses": censuses,
                "caps": caps, "reference": reference, "body_events": receipts,
                "transition": {"L": caps["Alo.top"], "U": caps["Ahi.bottom"], "R": [reference]}}
    except Exception as exc:
        raise _PartialObservation("Native leaf construction or observation failed",
                                  {"tickets": tickets, "censuses": censuses, "caps": caps,
                                   "body_events": receipts, "error": _error(exc),
                                   "partial": getattr(exc, "evidence", None)}) from exc
