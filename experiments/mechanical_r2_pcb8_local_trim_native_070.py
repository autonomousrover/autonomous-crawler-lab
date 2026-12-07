"""Read-only native measurements for the two fixed 070 local-trim targets.

The collector owns qualification, affine arithmetic, source authentication and
durable storage. Control construction operates only on new synthetic topology.
"""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import sys
from math import dist, hypot, isclose, isfinite
from pathlib import Path
from struct import pack

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace,
                                BRepBuilderAPI_MakeVertex, BRepBuilderAPI_MakeWire)
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepTools import BRepTools
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Vec

# The collector has already verified and loaded this exact sibling by absolute path.
prior = sys.modules["experiments.mechanical_r2_pcb8_topology_native_069"]
_legacy_path = Path(__file__).resolve().with_name("mechanical_r2_pcb8_topology_native_069.py")
if (Path(prior.__spec__.origin).resolve() != _legacy_path
        or sha256(_legacy_path.read_bytes()).hexdigest() !=
        "b551ebe8594d8b37db0812620ced54afb79380782d1592b64749cf4c6ac97dbb"):
    raise ImportError("070 requires the verified frozen 069 native observation primitives")


PROTOCOL = "6b3d14f08cb35c31948ddadfce1f9c3b04c2cbbf7edca6131d91804209b1cc40"
P_BREP = "3ee83cee32f3dc9b19154035d57d5680ca0bf1c0b681e97bf4f6508d6eb880af"
CONTROL_NAMES = ("stepped", "notch", "overlap", "off-plane", "reversed")


class ObservationError(ValueError):
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


class Journal:
    def __init__(self, case, emit):
        self.case, self.emit, self.sequence = case, emit, 0

    def save(self, kind, evidence):
        self.sequence += 1
        return self.emit(f"{self.case}-{self.sequence:03d}-{kind}", evidence)


@dataclass(frozen=True, eq=False)
class Handle(prior.Handle):
    journal: Journal
    label: str


def _scalar(value):
    value = float(value)
    return {"bits": pack(">d", value).hex(), "hex": value.hex(),
            "ratio": list(value.as_integer_ratio()) if isfinite(value) else None}


def _vec(values):
    return [_scalar(x) for x in values]


def _point(p, dim=3):
    return [p.X(), p.Y()] if dim == 2 else prior._xyz(p)


def _key(role, path):
    return "/".join(map(str, (role, *path)))


def _root(role, name, shape, journal):
    return Handle(role, name, shape, shape, (), journal, role)


def _ticket(owner, path, shape, label=None):
    return Handle(owner.role, owner.name, shape, owner.root, path, owner.journal,
                  label or _key(owner.role, path))


def _owner(handle):
    return _root(handle.role, handle.name, handle.root, handle.journal)


def snapshot(handle):
    state, raw = prior.snapshot(handle)
    return {"state": state, "brep": raw}


def _endpoint(handle):
    try:
        return snapshot(handle)
    except Exception as error:
        return {"error": prior._error(error)}


def _stable(endpoint):
    state = endpoint.get("state", {})
    return state.get("observation_stable") is True and state.get("valid") is True


def is_same(left, right):
    return bool(left.shape.IsSame(right.shape))


def is_equal(left, right):
    return bool(left.shape.IsEqual(right.shape))


def owns_occurrence(owner, handle, path):
    key = "/".join(map(str, path)) if isinstance(path, (list, tuple)) else path
    return key == _key(owner.role, handle.path) and prior.owns_occurrence(owner, handle)


def _tol(shape):
    return _scalar(shape.TShape().Tolerance())


def _inventory(owner):
    items = list(prior._walk(owner.shape))
    groups = prior._identities(items, owner.role)
    rows, vertices = [], {}
    for path, shape in items:
        kind = shape.ShapeType().name
        row = {"path": [owner.role, *path], "identity": groups[path],
               "handle": _ticket(owner, path, shape), **prior._pose(shape)}
        if kind in prior.TOLERANCED:
            row["tolerance"] = _tol(shape)
        if kind == "TopAbs_VERTEX":
            xyz = prior._xyz(BRep_Tool.Pnt_s(TopoDS.Vertex(shape)))
            row["xyz_mm"] = xyz
            row["xyz"] = _vec(xyz)
            vertices[groups[path]] = xyz
        rows.append(row)
    return rows, dict(items), groups, vertices


def _surface(face):
    surface = BRepAdaptor_Surface(face, True)
    if surface.GetType().name != "GeomAbs_Plane":
        raise ValueError("Expected a native planar support")
    plane = surface.Plane()
    u0, u1 = surface.FirstUParameter(), surface.LastUParameter()
    v0, v1 = surface.FirstVParameter(), surface.LastVParameter()
    u, v = u0 + .5 * (u1 - u0), v0 + .5 * (v1 - v0)
    point, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
    surface.D1(u, v, point, du, dv)
    normal = prior._xyz(du.Crossed(dv).Normalized())
    sign = prior._signed(face)
    chart = {"origin": _vec(prior._xyz(plane.Location())),
             "u_axis": _vec(prior._xyz(plane.XAxis().Direction())),
             "v_axis": _vec(prior._xyz(plane.YAxis().Direction()))}
    return surface, {"surface_type": surface.GetType().name, "chart": chart,
                     "geometric_normal": _vec(normal), "outward_normal": _vec([sign*x for x in normal]),
                     "normal_observation": {"uv": _vec([u,v]), "position": _vec(prior._xyz(point)),
                                            "du": _vec(prior._xyz(du)), "dv": _vec(prior._xyz(dv))},
                     "face_tolerance": _tol(face)}


def _measure_line(curve, dim, forward, row):
    row["kind"] = curve.GetType().name
    lo, hi = curve.FirstParameter(), curve.LastParameter()
    row["bounds"] = _vec([lo, hi])
    row["directed_bounds"] = _vec([lo, hi] if forward else [hi, lo])
    if row["kind"] != "GeomAbs_Line":
        raise ValueError("Expected a native GeomAbs_Line")
    line = curve.Line()
    row["origin"] = _vec(_point(line.Location(), dim))
    row["direction"] = _vec(_point(line.Direction(), dim))
    row["parameterization"] = "native-affine-line"
    row["adaptor"] = "BRepAdaptor_Curve2d" if dim == 2 else "BRepAdaptor_Curve"
    points = []
    row["values"] = []
    for parameter in (lo, hi):
        point = curve.Value(parameter)
        points.append(point)
        row["values"].append(_vec(_point(point, dim)))
    return points


def _association(expected, returned):
    return {"handle": returned, "intended_path": _key(expected.role,expected.path),
            "returned_pose": prior._pose(returned.shape), "expected_pose": prior._pose(expected.shape),
            "is_same": is_same(expected,returned), "is_equal": is_equal(expected,returned)}


def _coedge(owner, face_handle, surface, use, nodes, groups, row):
    path = tuple(use["path"])
    edge = TopoDS.Edge(nodes[path])
    face = TopoDS.Face(face_handle.shape)
    handle = _ticket(owner, path, edge)
    row.update(path=_key(owner.role, path), handle=handle, identity=groups[path],
               tolerance=_tol(edge), degenerated=bool(BRep_Tool.Degenerated_s(edge)),
               orientation=edge.Orientation().name, placement=prior._pose(edge),
               seam=False, vertices=[], curve2d={}, curve3d={}, surface_values=[],
               storage=None, storage_reason="The face-associated adaptor does not return a stored/computed flag.")
    ends = [(path+(i,), v) for i,v in enumerate(prior._children(edge))]
    for expected in (use["start"], use["end"]):
        (vp, vertex), = [(p,v) for p,v in ends if groups[p] == expected]
        row["vertices"].append({"path": _key(owner.role,vp), "handle": _ticket(owner,vp,vertex),
                                "identity": expected, "orientation": vertex.Orientation().name,
                                "xyz": _vec(prior._xyz(BRep_Tool.Pnt_s(TopoDS.Vertex(vertex)))),
                                "tolerance": _tol(vertex)})
    # The accumulated FORWARD/REVERSED edge determines native parameter sense.
    # The two signed direct vertex children independently identify its traversal.
    forward = prior._signed(edge) == 1
    row["parameter_sense"] = {"edge_orientation": edge.Orientation().name,
                              "ordered_native_vertex_ids": [use["start"], use["end"]]}
    c3 = BRepAdaptor_Curve(edge)
    bindings = row["native_associations"] = {}
    bindings["installed_edge"] = _association(handle,_ticket(owner,path,c3.Edge()))
    row["adaptor_3d_edge"] = bindings["installed_edge"]["handle"]
    # Verify the affine representation, rather than inferring its domain from Value samples.
    has3d = bool(c3.Is3DCurve())
    row["curve3d"]["has_native_3d_curve"] = has3d
    if not has3d or not bindings["installed_edge"]["is_equal"]:
        raise ValueError("Missing genuine 3D curve on the intended installed edge")
    basis3 = c3.Curve().Curve()
    row["curve3d"]["loaded_curve_type"] = basis3.DynamicType().Name() if basis3 is not None else None
    transform = c3.Trsf()
    row["curve3d"]["linear_transform"] = [_vec(transform.Value(i,j) for j in (1,2,3,4)) for i in (1,2,3)]
    row["curve3d"]["scale_factor"] = _scalar(transform.ScaleFactor())
    if row["curve3d"]["loaded_curve_type"] != "Geom_Line" or abs(transform.ScaleFactor()) != 1.:
        raise ValueError("Unverified installed line parameterization or metric transformation")
    _measure_line(c3, 3, forward, row["curve3d"])
    owner.journal.save("curve3d", {"path":row["path"],"native_associations":bindings,
                                   "curve3d":row["curve3d"],"vertices":row["vertices"]})
    c2 = BRepAdaptor_Curve2d(edge, face)
    row["adaptor_edge"] = _ticket(owner, path, c2.Edge())
    row["adaptor_face"] = _ticket(owner, face_handle.path, c2.Face(), face_handle.label)
    bindings["pcurve_edge"] = _association(handle,row["adaptor_edge"])
    bindings["pcurve_face"] = _association(face_handle,row["adaptor_face"])
    if not bindings["pcurve_edge"]["is_equal"] or not bindings["pcurve_face"]["is_equal"]:
        raise ValueError("Native pcurve adaptor changed the associated signed occurrence")
    # Geom2dAdaptor_Curve.Curve returns its loaded basis; actual storage remains unknown.
    basis2 = c2.Curve()
    row["curve2d"]["loaded_curve_type"] = basis2.DynamicType().Name() if basis2 is not None else None
    if row["curve2d"]["loaded_curve_type"] != "Geom2d_Line":
        raise ValueError("Cannot establish a loaded, affine native planar pcurve")
    uvpts = _measure_line(c2, 2, forward, row["curve2d"])
    for p in uvpts:
        row["surface_values"].append(_vec(prior._xyz(surface.Value(p.X(), p.Y()))))


def _face(owner, path, label, nodes, groups, vertices, result, seam_shape=None, seam_group=None):
    face = TopoDS.Face(nodes[path])
    handle = _ticket(owner, path, face, label)
    surface, data = _surface(face)
    result.update(data, path=label, occurrence_path=_key(owner.role,path), handle=handle,
                  identity=groups[path], placement=prior._pose(face), coedges=[], wire_inventory=[])
    expected_outer = BRepTools.OuterWire_s(face)
    for i, child in enumerate(prior._children(face)):
        wp = path+(i,)
        if child.ShapeType().name != "TopAbs_WIRE":
            raise ValueError("Unexpected face child")
        wire = prior._wire(wp, nodes, groups, vertices)
        result["wire_inventory"].append({"path": _key(owner.role,wp), "handle": _ticket(owner,wp,child),
                                         "outer": bool(child.IsSame(expected_outer)), "identity": groups[wp],
                                         "coedge_paths": [_key(owner.role,use["path"]) for use in wire["edge_uses"]]})
        for use in wire["edge_uses"]:
            record = {}
            result["coedges"].append(record)
            _coedge(owner,handle,surface,use,nodes,groups,record)
            record["seam"] = (bool(record["handle"].shape.IsSame(seam_shape)) if seam_shape is not None
                              else record["identity"] == seam_group)
            owner.journal.save("coedge",{"face":label, "coedge":record})
    return result


def _build_compound(role, name, faces, journal):
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for face in faces:
        builder.Add(compound, face)
    return _root(role, name, compound, journal)


def _protocol_controls():
    path = Path(__file__).resolve().parents[1] / "research/evidence/mechanical-pcb8-local-trim-070/preregistration/protocol-v3.json"
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != PROTOCOL:
        raise ValueError("Control construction protocol SHA mismatch")
    return json.loads(raw)["controls"]


def _make_control_faces(case, journal):
    spec = _protocol_controls()
    lower = spec["overlap_lower"] if case == "overlap" else spec["default_lower"]
    upper = spec[{"notch":"truncated_upper", "stepped":"positive_upper_L"}.get(case,"default_upper")]
    vertices, edges, faces, seams = {}, {}, [], []
    trace = {"case": case, "vertices": [], "edges": [], "faces": []}
    try:
        for side, polygon in (("lower",lower),("upper",upper)):
            offset = Fraction.from_float(.01) if case == "off-plane" and side == "upper" else 0
            x = float(Fraction(22)+offset)
            origin = gp_Pnt(x,193.25,141.)
            plane = gp_Pln(gp_Ax3(origin,gp_Dir(1,0,0),gp_Dir(0,1,0)))
            points = []
            for s,t in polygon:
                world = (Fraction(22)+offset, Fraction.from_float(193.25)+Fraction.from_float(float(s)),
                         Fraction(141)+Fraction.from_float(float(t)))
                xyz = tuple(float(n) for n in world)
                if xyz not in vertices:
                    maker = BRepBuilderAPI_MakeVertex(gp_Pnt(*xyz))
                    if not maker.IsDone():
                        raise ValueError("Control vertex builder failed")
                    vertex = maker.Vertex()
                    vertices[xyz] = vertex
                    trace["vertices"].append({"planned": [[q.numerator,q.denominator] for q in world],
                                              "passed": _vec(xyz), "observed": _vec(prior._xyz(BRep_Tool.Pnt_s(vertex)))})
                points.append(xyz)
            wire = BRepBuilderAPI_MakeWire()
            seam = None
            for a,b in zip(points, points[1:]+points[:1]):
                key = tuple(sorted((a,b)))
                if key not in edges:
                    maker = BRepBuilderAPI_MakeEdge(vertices[a],vertices[b])
                    if not maker.IsDone():
                        raise ValueError("Control edge builder failed")
                    edges[key] = (a,maker.Edge())
                first, native = edges[key]
                use = native if a == first else TopoDS.Edge(native.Reversed())
                wire.Add(use)
                trace["edges"].append({"side":side, "start":_vec(a), "end":_vec(b), "wire_done":bool(wire.IsDone())})
                if not wire.IsDone():
                    raise ValueError("Control wire builder failed")
                if {a,b} == {(x,193.25,141.),(x,194.25,141.)}:
                    seam = native
            if seam is None:
                raise ValueError("Control ring omitted the fixed seam")
            maker = BRepBuilderAPI_MakeFace(plane,wire.Wire(),True)
            if not maker.IsDone():
                raise ValueError("Control face builder failed")
            faces.append(maker.Face())
            seams.append(seam)
            trace["faces"].append({"side":side, "pose":prior._pose(faces[-1])})
    except Exception as error:
        trace["error"] = prior._error(error)
        journal.save("construction-error",trace)
        raise
    journal.save("construction",trace)
    return faces, seams


def _pair_phase(owner, faces, seams):
    """Measure construction incidence, before any dependent reversal is made."""
    row = {"owner":owner, "before":_endpoint(owner), "faces":{}}
    try:
        children = list(prior._children(owner.shape))
        if len(children) != 2 or not _stable(row["before"]):
            raise ValueError("Incomplete construction compound")
        for i,(side,source,seam) in enumerate(zip(("lower","upper"),faces,seams)):
            current = children[i]
            data = row["faces"][side] = {"path":_key(owner.role,(i,))}
            if not current.IsEqual(source):
                raise ValueError("Constructed face lost its signed source occurrence")
            face = TopoDS.Face(current)
            _, measured = _surface(face)
            data.update(measured, handle=_ticket(owner,(i,),face))
            matches = [(p,e) for p,e in prior._walk(face) if e.ShapeType().name == "TopAbs_EDGE" and e.IsSame(seam)]
            (path, edge), = matches
            ep = (i,*path)
            endpoints = list(enumerate(prior._children(edge)))
            ends = []
            for sense in (1,-1):
                (index,v), = [(index,v) for index,v in endpoints if prior._signed(v) == sense]
                ends.append({"handle":_ticket(owner,ep+(index,),v), "xyz":_vec(prior._xyz(BRep_Tool.Pnt_s(TopoDS.Vertex(v))))})
            data.update(seam={"handle":_ticket(owner,ep,edge), "pose":prior._pose(edge)}, seam_path=_key(owner.role,ep),
                        shared_s=[v["xyz"][1] for v in ends], vertices=ends,
                        signed_edge_orientation=edge.Orientation().name)
    except Exception as error:
        row["error"] = prior._error(error)
    row["after"] = _endpoint(owner)
    owner.journal.save("phase",row)
    if row.get("error") or row["before"] != row["after"] or not _stable(row["after"]):
        raise ObservationError("Could not measure stable construction ownership",row)
    return row


def _check_construction(phase, source_sense, case):
    lower, upper = (phase["faces"][s] for s in ("lower","upper"))
    target = _vec([source_sense,0,0])
    for side, data in (("lower",lower),("upper",upper)):
        if [v["ratio"] for v in data["outward_normal"]] != [v["ratio"] for v in target]:
            raise ObservationError("Unexpected measured construction normal",phase)
        s = [193.25,194.25]
        if (side=="lower") == (source_sense==1):
            s.reverse()
        if data["shared_s"] != _vec(s):
            raise ObservationError("Unexpected physical edge direction in the constructed pair",phase)
    shared = is_same(lower["seam"]["handle"],upper["seam"]["handle"])
    endpoints = [is_same(a["handle"],b["handle"])
                 for a,b in zip(lower["vertices"],reversed(upper["vertices"]))]
    if case == "off-plane":
        if shared or any(endpoints):
            raise ObservationError("Separated construction supports share native topology",phase)
    elif not shared or not all(endpoints):
        raise ObservationError("Construction failed to preserve actual shared edge and endpoints",phase)


def _bundle(owner, face_specs, edge_specs, source_sha=None):
    bundle = {"case":owner.role, "owner":owner, "owner_id":owner.role, "before":_endpoint(owner),
              "faces_by_path":{}, "edges":{}, "owner_inventory":[],
              "source_brep_sha256":source_sha, "orientation_base":None, "construction":None}
    journal = owner.journal
    journal.save("owner-before",{"owner_id":owner.role,"endpoint":bundle["before"]})
    try:
        if not _stable(bundle["before"]):
            raise ValueError("Unstable or invalid owner before observation")
        rows,nodes,groups,vertices = _inventory(owner)
        bundle["owner_inventory"] = rows
        journal.save("inventory",{"owner_id":owner.role,"owner_inventory":rows})
        for path,label,seam_shape,seam_group in face_specs:
            record = bundle["faces_by_path"][label] = {}
            _face(owner,path,label,nodes,groups,vertices,record,seam_shape,seam_group)
            journal.save("face",{"owner_id":owner.role,"face":record})
        for name, lower, upper, axis, bounds in edge_specs:
            pair = {"lower_face_path":lower, "upper_face_path":upper, "s_axis":axis,
                    "s_bounds":_vec(bounds), "seam_paths":{}}
            bundle["edges"][name] = pair
            for side,label in (("lower",lower),("upper",upper)):
                found, = [edge["path"] for edge in bundle["faces_by_path"][label]["coedges"] if edge["seam"]]
                pair["seam_paths"][side] = found
    except Exception as error:
        bundle["error"] = prior._error(error)
    bundle["after"] = _endpoint(owner)
    if bundle.get("error") or bundle["before"] != bundle["after"] or not _stable(bundle["after"]):
        journal.save("incomplete-owner",bundle)
        raise ObservationError("Native owner or face acquisition failed",bundle)
    return bundle


def _control_bundle(owner, case, seams):
    labels = [f"{case}/{side}" for side in ("lower","upper")]
    faces = [((i,),label,seam,None) for i,(label,seam) in enumerate(zip(labels,seams))]
    return _bundle(owner,faces,[(case,*labels,1,(193.25,194.25))])


def _control(case,journal):
    faces,seams = _make_control_faces(case,journal)
    natural = _build_compound(case+"-natural",case+"-natural",faces,journal)
    first = _pair_phase(natural,faces,seams)
    _check_construction(first,1,case)
    ordinary_faces = [TopoDS.Face(face.Reversed()) for face in faces]
    role = case+"-base" if case == "reversed" else case
    owner = _build_compound(role,role,ordinary_faces,journal)
    ordinary = _pair_phase(owner,ordinary_faces,seams)
    _check_construction(ordinary,-1,case)
    natural_after = _endpoint(natural)
    journal.save("natural-after-reversal",{"owner_id":natural.role,"after":natural_after})
    if first["before"] != natural_after or not _stable(natural_after):
        raise ObservationError("Construction source changed during ordinary reversal",natural_after)
    construction = {}
    for side in ("lower","upper"):
        a,b = first["faces"][side],ordinary["faces"][side]
        association = _association(a["handle"],b["handle"])
        journal.save("reversal-association",{"side":side, "source_role":natural.role,
                                            "ordinary_role":owner.role, "association":association})
        if not association["is_same"] or association["is_equal"]:
            raise ObservationError("Ordinary reversal lost its source identity or signed difference",association)
        construction[side] = {"natural_face":a["handle"], "face":b["handle"],
                              "natural_outward_normal":a["outward_normal"],"ordinary_outward_normal":b["outward_normal"],
                              "natural_shared_s":a["shared_s"],"ordinary_shared_s":b["shared_s"],
                              "natural_seam_path":a["seam_path"],"ordinary_seam_path":b["seam_path"],
                              "natural_occurrence":{"owner":natural,"path":a["path"],"pose":prior._pose(a["handle"].shape)},
                              "ordinary_occurrence":{"owner":owner,"path":b["path"],"pose":prior._pose(b["handle"].shape)}}
    bundle = _control_bundle(owner,case,seams)
    if case == "reversed":
        ordinary_faces[1] = TopoDS.Face(ordinary_faces[1].Reversed())
        final_owner = _build_compound(case,case,ordinary_faces,journal)
        negative = _control_bundle(final_owner,case,seams)
        base = {"owner":owner, "before":bundle["before"], "after":_endpoint(owner),
                "owner_inventory":bundle["owner_inventory"],
                "faces":{side:bundle["faces_by_path"][case+"/"+side] for side in ("lower","upper")}}
        journal.save("base-after-reversal",base)
        if base["after"] != base["before"] or not _stable(base["after"]):
            raise ObservationError("Ordinary owner changed during upper-only reversal",base)
        negative["orientation_base"] = base
        bundle = negative
    bundle["construction"] = construction
    return bundle


def _eligible_readback(current, reference):
    # Reuse the exact numerical gates from the registered 069 readback (mm, mm3, mm5).
    keys = ("sha256","root_type","owner","owner_role","occurrence_path","flags","free","dimension",
            "shape_counts","placement","occurrences","shells_closed","solid_count","closed")
    if any(current[k] != reference[k] for k in keys):
        return False
    a, b = current["properties"], reference["properties"]
    inertia = [tuple(v for row in x["central_inertia_mm5"] for v in row) for x in (a,b)]
    return (len(inertia[0]) == len(inertia[1]) == 9
            and dist(*inertia) <= 1e-7 + 1e-9*hypot(*inertia[1])
            and dist(a["com_mm"],b["com_mm"]) < 1e-4
            and len(a["bounds_mm"]) == len(b["bounds_mm"]) == 2
            and all(dist(x,y) < .002 for x,y in zip(a["bounds_mm"],b["bounds_mm"]))
            and isclose(a["volume_mm3"],b["volume_mm3"],rel_tol=2e-6,abs_tol=1e-6))


def observe_case(case, authenticated, *, emit):
    journal = Journal(case, emit)
    try:
        if case == "P":
            raw = authenticated["selected_brep"]
            if sha256(raw).hexdigest() != P_BREP:
                raise ValueError("Selected P BREP digest mismatch")
            decoded = prior.decode(raw)
            owner = _root("P",decoded.name,decoded.shape,journal)
            restored = _endpoint(owner)
            journal.save("readback",{"source_sha256":P_BREP,"restored":restored})
            archived = authenticated["archived_census"]
            if (not _stable(restored) or restored["brep"] != raw
                    or not _eligible_readback(restored["state"],archived["before"]["state"])
                    or archived["before"] != archived["after"]):
                raise ObservationError("P readback differs from the authenticated state",restored)
            specs, edges = [], []
            for name, group, lo, hi, axis, bounds in (("E5",5,5,0,1,(193.25,194.25)),
                                                      ("E6",6,6,1,0,(22.,26.1))):
                labels = []
                for index in (lo,hi):
                    path = (0,0,index)
                    label = f"P/face/0.0.{index}"
                    specs.append((path,label,None,f"P/TopAbs_EDGE/{group}"))
                    labels.append(label)
                edges.append((name,*labels,axis,bounds))
            bundle = _bundle(owner,specs,edges,P_BREP)
        elif case in CONTROL_NAMES and authenticated is None:
            bundle = _control(case,journal)
        else:
            raise ValueError("Unknown case or unexpected input source")
    except Exception as error:
        journal.save("exception",{"case":case, "error":prior._error(error)})
        raise
    emit(f"{case}-observed",bundle)
    return bundle


def classify(face, packed_uv, *, uv_tol, use_bbox, gap_check_tol):
    owner = _owner(face)
    row = {"face_path":face.label, "occurrence_path":_key(face.role,face.path),
           "uv_tol":uv_tol, "use_bbox":use_bbox, "gap_check_tol":gap_check_tol,
           "before":_endpoint(owner), "face_before":_endpoint(face)}
    row["requested_packed_uv"] = _vec(packed_uv)
    try:
        if not _stable(row["before"]) or not _stable(row["face_before"]):
            raise ValueError("Unstable query operand")
        point = gp_Pnt2d(*packed_uv)
        row["packed_uv"] = _vec(_point(point,2))
        face.journal.save("query-before",row)
        classifier = BRepClass_FaceClassifier(TopoDS.Face(face.shape),point,uv_tol,use_bbox,gap_check_tol)
        row["native_state"] = classifier.State().name
        row["state"] = row["native_state"].removeprefix("TopAbs_")
        row["no_wires"] = classifier.NoWires()
        row["rejected"] = classifier.Rejected()
        if type(row["no_wires"]) is not bool or type(row["rejected"]) is not bool:
            raise ValueError("Classifier did not expose native boolean flags")
        row["packed_uv_after"] = _vec(_point(point,2))
    except Exception as error:
        row["error"] = prior._error(error)
    row["after"], row["face_after"] = _endpoint(owner), _endpoint(face)
    face.journal.save("classification",row)
    if (row.get("error") or row["before"] != row["after"] or row["face_before"] != row["face_after"]
            or not _stable(row["after"]) or not _stable(row["face_after"])):
        raise ObservationError("Native classification or endpoint observation failed",row)
    return row
