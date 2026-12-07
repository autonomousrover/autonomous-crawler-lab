"""Pure 070 contracts. Opaque handles and native observations are synthetic."""
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from math import inf, nextafter
import gzip
import hashlib
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
import warnings
from unittest.mock import Mock, patch
from zipfile import ZipFile

from experiments import mechanical_r2_pcb8_local_trim_070 as subject


CONTROL_NAMES = ("stepped", "notch", "overlap", "off-plane", "reversed")
TARGET_NAMES = ("E5", "E6")
CASES = (*CONTROL_NAMES, "P")
SCOPE = Path("research/evidence/mechanical-pcb8-local-trim-070/preregistration")
METHOD = json.loads((SCOPE / "protocol-v3.json").read_bytes())
ORIGIN = (22., 193.25, 141.)
CLASSIFIER = dict(uv_tol=1e-7, use_bbox=False, gap_check_tol=0.1)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def q(x):
    return Fraction.from_float(float(x))


def scalar(x):
    raw = float(x)
    return {"bits": struct.pack(">d", raw).hex(), "hex": raw.hex(),
            "ratio": list(raw.as_integer_ratio())}


def vector(x):
    return [scalar(v) for v in x]


def binary(record):
    return struct.unpack(">d", bytes.fromhex(record["bits"]))[0]


def point(rows):
    return tuple(binary(x) for x in rows)


def plane(a, u, v):
    return dict(origin=vector(a), u_axis=vector(u), v_axis=vector(v))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def to_uv(world, chart):
    relative = tuple(q(x) - q(y) for x, y in zip(world, point(chart["origin"])))
    return tuple(dot(relative, point(chart[key])) for key in ("u_axis", "v_axis"))


def line(origin, direction, length, reverse=False):
    raw_ends = [origin, tuple(a + q(length) * v for a, v in zip(origin, direction))]
    return dict(kind="GeomAbs_Line", origin=vector(origin), direction=vector(direction),
                bounds=vector([0., length]), directed_bounds=vector([length, 0.] if reverse else [0., length]),
                values=[vector(x) for x in raw_ends], parameterization="native-affine-line")


@dataclass(frozen=True)
class Ticket:
    """Synthetic live handle. Equality of coordinates never identifies this ticket."""
    group: str
    orientation: int = 1

    def __deepcopy__(self, memo):
        return self


def snapshot(label):
    payload = ("synthetic BREP " + label).encode()
    return {"brep": payload, "state": {"sha256": sha(payload), "observation_stable": True,
                                      "valid": True, "flags": [True, [True, False]],
                                      "tolerances_mm": vector([1e-7]), "placement": "identity"}}


def world_ring(ring, x=22.):
    return [(x, float(q(193.25) + q(s)), float(q(141.) + q(t))) for s, t in ring]


def pair_faces(case):
    specs = METHOD["controls"]
    low, high = specs["default_lower"], specs["default_upper"]
    if case == "stepped":
        high = specs["positive_upper_L"]
    if case == "notch":
        high = specs["truncated_upper"]
    if case == "overlap":
        low = specs["overlap_lower"]
    if case in TARGET_NAMES:
        e5 = case == "E5"
        if e5:
            low = [(22.,193.25,138.),(22.,193.25,141.),(22.,194.25,141.),(22.,194.25,138.)]
            high = [(22.,193.25,141.),(22.,193.25,141.1),(22.,201.25,141.1),
                    (22.,201.25,138.),(22.,194.25,138.),(22.,194.25,141.)]
            charts = [plane((22.,193.25,138.),(0.,0.,1.),(0.,-1.,0.)),
                      plane(ORIGIN,(0.,0.,1.),(0.,-1.,0.))]
            return low, high, charts, ("P/face/0.0.5","P/face/0.0.0"), 1, (193.25,194.25)
        low = [(22.,193.25,138.),(26.1,193.25,138.),(26.1,193.25,141.),(22.,193.25,141.)]
        high = [(22.,193.25,141.),(26.1,193.25,141.),(26.1,193.25,141.1),(22.,193.25,141.1)]
        charts = [plane((22.,193.25,138.),(0.,0.,1.),(1.,0.,0.)),
                  plane(ORIGIN,(0.,0.,1.),(1.,0.,0.))]
        return low, high, charts, ("P/face/0.0.6","P/face/0.0.1"), 0, (22.,26.1)
    x = 22.01 if case == "off-plane" else 22.
    return (list(reversed(world_ring(low))), list(reversed(world_ring(high,x))),
            [plane(ORIGIN,(0.,1.,0.),(0.,0.,1.)),plane((x,193.25,141.),(0.,1.,0.),(0.,0.,1.))],
            (f"{case}/lower",f"{case}/upper"), 1, (193.25,194.25))


class FixtureObserver:
    """Ordinary Python stand-in for calls, with separately resolved owner paths."""
    def __init__(self):
        self.owner = Ticket("P")
        self.binding = {}
        self.face_rows = {}
        self.emissions = []
        self.witness_calls = []
        self.case_calls = []
        self.bundles = {}
        upstream = Path("research/evidence/mechanical-pcb8-topology-069/attempt01")
        self.raw = (upstream / "band-0-entire-tray-intersection-original.brep").read_bytes()
        self.retained = json.loads(gzip.decompress(
            (upstream / "band-0-entire-tray-intersection-census.json.gz").read_bytes()))

    def snapshot(self, owner):
        now = snapshot(owner.group)
        if owner is self.owner:
            now = {"state": deepcopy(self.retained["before"]["state"]), "brep": self.raw}
        return now

    def owns_occurrence(self, owner, item, path):
        return self.binding.get((owner, path)) is item

    def is_same(self, a, b):
        return a.group == b.group

    def is_equal(self, a, b):
        return self.is_same(a,b) and a.orientation == b.orientation

    def observed_face(self, owner, path, ring, chart, s_axis, bounds, sense=-1):
        handle = Ticket(path, sense)
        self.binding[(owner,path)] = handle
        normal = [0., 0., 0.]
        normal[1-s_axis] = 1.
        edges = []
        for i,(a,b) in enumerate(zip(ring, (*ring[1:],ring[0]))):
            exact_a, exact_b = tuple(map(q,a)),tuple(map(q,b))
            s0,s1 = bounds
            seam = a[2] == b[2] == 141. and {a[s_axis],b[s_axis]} == {s0,s1}
            edge_path = f"{path}/wire/0/edge/{i}"
            owner_kind = "P" if owner == self.owner else owner.group
            edge_id = f"{owner_kind}:{min(a,b)}:{max(a,b)}"
            forward = exact_a < exact_b
            coedge = Ticket(edge_id, 1 if forward else -1)
            self.binding[(owner,edge_path)] = coedge
            vertices = []
            for label, xyz in (("start",a),("end",b)):
                node = Ticket(f"{owner_kind}:{xyz}")
                node_path = f"{edge_path}/{label}"
                self.binding[(owner,node_path)] = node
                vertices.append(dict(path=node_path,handle=node,xyz=vector(xyz),tolerance=scalar(1e-7)))
            p0,p1 = (exact_a,exact_b) if forward else (exact_b,exact_a)
            delta = tuple(v-u for u,v in zip(p0,p1))
            length = sum(abs(x) for x in delta)
            direction = tuple(v/length for v in delta)
            uv0 = to_uv(p0,chart)
            duv = tuple(dot(direction,point(chart[k])) for k in ("u_axis","v_axis"))
            l2,l3 = line(uv0,duv,length,not forward),line(p0,direction,length,not forward)
            surface_values = []
            for uv in l2["values"]:
                u,v = map(q,point(uv))
                surface_values.append(vector([q(o)+u*q(x)+v*q(y) for o,x,y in zip(
                    point(chart["origin"]),point(chart["u_axis"]),point(chart["v_axis"]))]))
            edges.append(dict(path=edge_path,handle=coedge,vertices=vertices,curve2d=l2,curve3d=l3,
                              surface_values=surface_values,adaptor_edge=coedge,adaptor_3d_edge=coedge,adaptor_face=handle,
                              storage=None,storage_reason="synthetic unobserved storage",
                              degenerated=False,seam=seam,tolerance=scalar(1e-7)))
        wire_path = f"{path}/wire/0"
        wire = Ticket(wire_path, sense)
        self.binding[(owner,wire_path)] = wire
        row = dict(path=path,occurrence_path=path,handle=handle,chart=chart,outward_normal=vector([sense*x for x in normal]),
                   geometric_normal=vector(normal),face_tolerance=scalar(1e-7),surface_type="GeomAbs_Plane",
                   wire_inventory=[dict(path=wire_path,handle=wire,outer=True,
                                        coedge_paths=[e["path"] for e in edges])],
                   coedges=edges)
        self.face_rows[handle] = (owner,row)
        return row

    def make_bundle(self, case):
        owner = self.owner if case in TARGET_NAMES else Ticket(case)
        low,high,charts,paths,axis,bounds = pair_faces(case)
        orientation_base = None
        if case == "reversed":
            base = Ticket("reversed-base")
            # Build the ordinary base first, then reuse its underlying face and edge identities.
            base_faces = {k:self.observed_face(base,path,ring,chart,axis,bounds)
                          for k,path,ring,chart in zip(("lower","upper"),paths,(low,high),charts)}
            orientation_base = dict(owner=base,before=self.snapshot(base),after=self.snapshot(base),faces=base_faces)
            faces = {}
            for k,original in base_faces.items():
                ring = low if k=="lower" else list(reversed(high))
                idx = 0 if k=="lower" else 1
                current = self.observed_face(owner,paths[idx],ring,charts[idx],axis,bounds,-1 if k=="lower" else 1)
                current["handle"] = Ticket(original["handle"].group, -1 if k=="lower" else 1)
                self.binding[(owner,current["path"])] = current["handle"]
                old_edges = {frozenset(point(v["xyz"]) for v in e["vertices"]):e for e in original["coedges"]}
                for e in current["coedges"]:
                    source = old_edges[frozenset(point(v["xyz"]) for v in e["vertices"])]
                    e["handle"] = Ticket(source["handle"].group,e["handle"].orientation)
                    e["adaptor_edge"] = e["adaptor_3d_edge"] = e["handle"]
                    e["adaptor_face"] = current["handle"]
                    self.binding[(owner,e["path"])] = e["handle"]
                    for v in e["vertices"]:
                        vertex = next(a for a in source["vertices"] if a["xyz"]==v["xyz"])
                        v["handle"] = vertex["handle"]
                        self.binding[(owner,v["path"])] = v["handle"]
                self.face_rows[current["handle"]] = (owner,current)
                faces[k] = current
        else:
            faces = {k:self.observed_face(owner,path,ring,chart,axis,bounds)
                     for k,path,ring,chart in zip(("lower","upper"),paths,(low,high),charts)}
        shared = {k:next(e["path"] for e in f["coedges"] if e["seam"]) for k,f in faces.items()}
        edges = {case: dict(lower_face_path=faces["lower"]["path"], upper_face_path=faces["upper"]["path"],
                            seam_paths=shared,s_axis=axis,s_bounds=vector(bounds))}
        if case not in TARGET_NAMES:
            ordinary = orientation_base["faces"] if orientation_base else faces
            construction = {}
            for label,row in ordinary.items():
                e = next(v for v in row["coedges"] if v["seam"])
                s0,s1 = [point(v["xyz"])[axis] for v in e["vertices"]]
                construction[label] = dict(
                    face=row["handle"], natural_face=Ticket(row["handle"].group,1),
                    natural_outward_normal=vector([1.,0.,0.]), natural_shared_s=vector([s1,s0]),
                    ordinary_outward_normal=row["outward_normal"], ordinary_shared_s=vector([s0,s1]))
        else:
            construction = None
        inventory = [dict(path=owner.group, handle=owner, shape_type="TopAbs_COMPOUND",
                          identity=owner.group, orientation=1)]
        for f in faces.values():
            inventory.append(dict(path=f["path"],handle=f["handle"],shape_type="TopAbs_FACE",
                                  identity=f["handle"].group,orientation=f["handle"].orientation))
            wire,=f["wire_inventory"]
            inventory.append(dict(path=wire["path"],handle=wire["handle"],shape_type="TopAbs_WIRE",
                                  identity=wire["handle"].group,orientation=wire["handle"].orientation))
            for e in reversed(f["coedges"]):  # Direct inventory order need not be wire traversal order.
                inventory.append(dict(path=e["path"],handle=e["handle"],shape_type="TopAbs_EDGE",
                                      identity=e["handle"].group,orientation=e["handle"].orientation))
                for v in e["vertices"]:
                    inventory.append(dict(path=v["path"],handle=v["handle"],shape_type="TopAbs_VERTEX",
                                          identity=v["handle"].group,orientation=v["handle"].orientation,
                                          xyz=v["xyz"]))
        return dict(case=case,owner=owner,owner_id=owner.group,before=self.snapshot(owner),after=self.snapshot(owner),
                    faces_by_path={row["path"]:row for row in faces.values()},edges=edges,
                    owner_inventory=inventory,orientation_base=orientation_base,construction=construction,
                    source_brep_sha256=sha(self.raw) if case in TARGET_NAMES else None)

    def make_parent(self):
        a,b = [self.make_bundle(edge) for edge in TARGET_NAMES]
        inventory = deepcopy(self.retained["occurrences"])
        # Full independent roster comes from the durable 069 census. Its live
        # Python stand-ins are bound to the same one synthetic decoded P owner.
        by_path = {}
        flags = self.retained["before"]["state"]["flags"][1:]
        assert len(flags) == len(inventory)
        for row,raw_flags in zip(inventory,flags):
            if row["shape_type"] in {"TopAbs_FACE","TopAbs_EDGE","TopAbs_VERTEX"}:
                row["tolerance"] = scalar(float.fromhex(raw_flags[-1]))
            path = "/".join(map(str,row["path"]))
            sign = -1 if row["orientation"].endswith("REVERSED") else 1
            item = self.owner if row["path"] == ["P"] else Ticket(row["identity"], sign)
            row["handle"] = item
            self.binding[(self.owner,path)] = item
            by_path[tuple(row["path"])] = row
        faces = {**a["faces_by_path"],**b["faces_by_path"]}
        edges = {**a["edges"],**b["edges"]}
        for path,dossier in faces.items():
            source = next(r for r in self.retained["faces"] if r["id"] == path)
            face_path = tuple(source["path"])
            old_handle = dossier["handle"]
            dossier["handle"] = by_path[face_path]["handle"]
            dossier["face_tolerance"] = by_path[face_path]["tolerance"]
            for key in ("geometric_normal","outward_normal"):
                dossier[key] = vector(source[key])
            self.face_rows[dossier["handle"]] = self.face_rows.pop(old_handle)
            dossier["occurrence_path"] = "/".join(map(str,face_path))
            self.binding[(self.owner,path)] = dossier["handle"]
            sw,=source["wires"]
            wire,=dossier["wire_inventory"]
            wire_path=("P",*sw["path"])
            wire.update(path="/".join(map(str,wire_path)),handle=by_path[wire_path]["handle"])
            for coedge in dossier["coedges"]:
                endpoints = {point(v["xyz"]) for v in coedge["vertices"]}
                retained = next(use for use in sw["edge_uses"] if endpoints == {
                    tuple(self.retained["vertices"][use[key]]) for key in ("start","end")})
                key = ("P",*retained["path"])
                old_path = coedge["path"]
                coedge["path"] = "/".join(map(str,key))
                coedge["handle"] = by_path[key]["handle"]
                coedge["tolerance"] = by_path[key]["tolerance"]
                coedge["adaptor_edge"] = coedge["adaptor_3d_edge"] = coedge["handle"]
                coedge["adaptor_face"] = dossier["handle"]
                prior = self.retained["edges"][retained["edge"]]
                r0,r1 = prior["parameter_range"]
                n0,n1 = prior["curve_endpoints_mm"]
                direction = [(q(y)>q(x))-(q(y)<q(x)) for x,y in zip(n0,n1)]
                # Coefficients are synthetic. Preserve measured ranges and Value
                # endpoints bit-for-bit, including the E7 exact-equation residual.
                origin = [float(q(x)-q(r0)*d) for x,d in zip(n0,direction)]
                reversed_bounds = point(coedge["vertices"][0]["xyz"]) == tuple(n1)
                coedge["curve3d"] = {
                    **coedge["curve3d"],"origin":vector(origin),"direction":vector(direction),
                    "bounds":vector((r0,r1)),
                    "directed_bounds":vector((r1,r0) if reversed_bounds else (r0,r1)),
                    "values":[vector(n0),vector(n1)],
                }
                for v in coedge["vertices"]:
                    raw = next(row for k,row in by_path.items()
                               if k[:-1]==key and tuple(row["xyz_mm"])==point(v["xyz"]))
                    v.update(path="/".join(map(str,raw["path"])),handle=raw["handle"],tolerance=raw["tolerance"])
                for spec in edges.values():
                    for side in ("lower","upper"):
                        if spec["seam_paths"][side]==old_path:
                            spec["seam_paths"][side]=coedge["path"]
            wire["coedge_paths"]=[e["path"] for e in dossier["coedges"]]
        return {**a,"case":"P","faces_by_path":faces,"edges":edges,"owner_inventory":inventory}

    def observe_case(self, case, authenticated, *, emit):
        self.case_calls.append(case)
        bundle = self.bundles.get(case) or (self.make_parent() if case == "P" else self.make_bundle(case))
        if case == "P":
            assert authenticated["selected_brep"] == self.raw
        else:
            assert authenticated is None
        self.emissions.append(emit(f"{case}-observed", bundle))
        return bundle

    def classify(self, face, packed_uv, **settings):
        owner, row = self.face_rows[face]
        self.witness_calls.append((face, packed_uv, settings))
        assert settings == CLASSIFIER
        # Independent point-in-polygon fake. Main must still establish full-strip exclusion.
        polygon = [to_uv(point(e["vertices"][0]["xyz"]),row["chart"]) for e in row["coedges"]]
        x,y = map(q,packed_uv)
        hits = sum((a[1]>y) != (b[1]>y) and x < a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
                   for a,b in zip(polygon,(*polygon[1:],polygon[0])))
        now = self.snapshot(owner)
        face_state = self.snapshot(face)
        return dict(state="IN" if hits%2 else "OUT",face_path=row["path"],
                    packed_uv=vector(packed_uv), packed_uv_after=vector(packed_uv),
                    no_wires=False,rejected=False,**settings,before=now,after=deepcopy(now),
                    face_before=face_state,face_after=deepcopy(face_state))


class ExactMathContract(unittest.TestCase):
    def setUp(self):
        self.rect = ((q(0.),q(1.)),(q(0.),q(.05)))

    def clip(self,a,b):
        return subject.clip_open_segment(tuple(map(q,a)),tuple(map(q,b)),self.rect)

    def test_continuous_crossing_reports_strict_interval(self):
        hit = self.clip((-.5,.025),(1.5,.025))
        self.assertEqual(hit, (Fraction(1,4),False,Fraction(3,4),False))

    def test_on_boundary_and_corner_only_do_not_intersect(self):
        for a,b in (((0.,0.),(1.,0.)), ((-1.,-.01),(0.,0.)), ((1.,0.),(1.,.05))):
            with self.subTest(a=a,b=b):
                self.assertIsNone(self.clip(a,b))

    def test_interior_endpoint_is_included_even_for_a_tiny_segment(self):
        almost = float.fromhex('0x1.fffffffffffffp-1')
        hit = self.clip((almost,.025),(1.,.025))
        self.assertEqual(hit,(Fraction(0),True,Fraction(1),False))

    def test_point_of_a_degenerate_segment_is_not_erased_by_interval_clipping(self):
        hit = self.clip((.5,.025),(.5,.025))
        self.assertEqual(hit,(Fraction(0),True,Fraction(1),True))
        self.assertIsNone(self.clip((.5,0.),(.5,0.)))

    def test_exact_sub_ulp_offset_from_translated_plane_does_not_snap(self):
        tiny = Fraction(1,2**60)
        self.assertEqual(float(Fraction(141)+tiny),141.)
        hit = subject.clip_open_segment((Fraction(0),tiny),(Fraction(1),tiny),self.rect)
        self.assertEqual(hit,(Fraction(0),False,Fraction(1),False))

    def test_chart_rejects_non_orthogonal_or_non_signed_permutation_axes(self):
        world=(q(22.),q(193.75),q(141.)+q(.05)/2)
        for u,v in (((0.,1.,0.),(0.,1.,0.)),((0.,.999999,0.),(0.,0.,1.))):
            with self.subTest(u=u,v=v), self.assertRaises(ValueError):
                subject.pack_seed(plane(ORIGIN,u,v),world)

    def test_final_uv_only_packed_after_exact_world_inverse(self):
        world = (q(22.),q(193.75),q(141.)+q(.05)/2)
        chart=plane(ORIGIN,(0.,1.,0.),(0.,0.,1.))
        proof=subject.pack_seed(chart,world)
        self.assertEqual(proof["packed_uv"],(.5,.025))
        self.assertEqual(proof["packed_bits"],vector((.5,.025)))
        self.assertNotEqual(float(world[2])-141.,.025)


class NativeCoedgeContract(unittest.TestCase):
    def setUp(self):
        self.obs=FixtureObserver()
        self.bundle=self.obs.make_bundle("stepped")
        self.face=next(iter(self.bundle["faces_by_path"].values()))
        self.edge=next(row for row in self.face["coedges"] if row["seam"])

    def certify(self,edge=None):
        return subject.certify_coedge(self.bundle["owner"],self.face,
                                      self.edge if edge is None else edge,self.obs)

    def test_associated_native_affine_is_accepted_with_unknown_storage(self):
        proof=self.certify()
        self.assertEqual(proof["start_xyz"],tuple(map(q,point(self.edge["vertices"][0]["xyz"]))))
        self.assertEqual(proof["end_xyz"],tuple(map(q,point(self.edge["vertices"][1]["xyz"]))))
        self.assertIs(proof["storage"],None)

    def test_rounded_world_values_cannot_hide_exact_uv_seam_offset(self):
        delta = Fraction(1,2**50)
        self.assertEqual(float(q(141.)+delta),141.)
        certificates=[]
        for edge in self.face["coedges"]:
            original_surface=deepcopy(edge["surface_values"])
            original_native=deepcopy(edge["curve3d"])
            original_vertices=deepcopy(edge["vertices"])
            native_uv=edge["curve2d"]
            shifted_origin=q(binary(native_uv["origin"][1]))+delta
            self.assertEqual(q(float(shifted_origin)),shifted_origin)
            native_uv["origin"][1]=scalar(shifted_origin)
            chart=self.face["chart"]
            for j,bound in enumerate(native_uv["bounds"]):
                t=q(binary(bound))
                exact_uv=tuple(q(o)+t*q(d) for o,d in zip(
                    point(native_uv["origin"]),point(native_uv["direction"])))
                self.assertEqual(tuple(q(float(x)) for x in exact_uv),exact_uv)
                native_uv["values"][j]=vector(exact_uv)
                u,v=map(q,point(native_uv["values"][j]))
                edge["surface_values"][j]=vector(
                    q(o)+u*q(x)+v*q(y) for o,x,y in zip(point(chart["origin"]),
                                                        point(chart["u_axis"]),point(chart["v_axis"])))
            self.assertEqual(edge["surface_values"],original_surface)
            self.assertEqual(edge["curve3d"],original_native)
            self.assertEqual(edge["vertices"],original_vertices)
            proof=self.certify(edge)
            self.assertEqual(proof["corroboration"]["max_affine_squared_mm2"],delta**2)
            certificates.append(proof)
        for a,b in zip(certificates,(*certificates[1:],certificates[0])):
            self.assertEqual(a["end_xyz"],b["start_xyz"])
        with self.assertRaisesRegex(ValueError,"exact.*shared.*seam"):
            subject.evaluate_case(self.bundle,self.obs,Mock())

    def test_affine_slope_mismatch_cannot_be_fit_from_endpoint_samples(self):
        edge = deepcopy(self.edge)
        edge["curve2d"]["direction"][0]=scalar(.9999999999999999)
        with self.assertRaises(ValueError):
            self.certify(edge)

    def test_wrong_adaptor_face_or_edge_association_denies(self):
        for key in ("adaptor_edge","adaptor_face","adaptor_3d_edge"):
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.certify({**self.edge,key:Ticket("unrelated")})
        handle = self.edge["handle"]
        with self.subTest(defect="same-edge-opposite-sense"), self.assertRaises(ValueError):
            self.certify({**self.edge, "adaptor_3d_edge": Ticket(handle.group, -handle.orientation)})
        missing = {key: value for key, value in self.edge.items() if key != "adaptor_3d_edge"}
        with self.subTest(defect="missing-3d-association"), self.assertRaises(ValueError):
            self.certify(missing)

    def test_wrong_directed_parameter_sense_and_shortened_bounds_deny(self):
        for defect in ("sense","short"):
            with self.subTest(defect=defect),self.assertRaises(ValueError):
                edge=deepcopy(self.edge)
                if defect=="sense":
                    edge["curve2d"]["directed_bounds"].reverse()
                else:
                    edge["curve3d"]["bounds"][1]=scalar(.75)
                self.certify(edge)

    def test_nonfinite_binary_or_contradictory_scalar_receipt_denies(self):
        for scalar_ in ({"bits":"7ff0000000000000","hex":"inf","ratio":[1,1]},
                        {**scalar(0.),"hex":(.1).hex()}):
            edge=deepcopy(self.edge)
            edge["curve2d"]["origin"][0]=scalar_
            with self.subTest(scalar_=scalar_),self.assertRaises(ValueError):
                self.certify(edge)

    def translated_native_line(self, delta):
        edge = deepcopy(self.edge)
        for j,n in enumerate(delta):
            row = edge["curve3d"]
            row["origin"][j] = scalar(q(binary(row["origin"][j])) + q(n))
            for endpoint in row["values"]:
                endpoint[j] = scalar(q(binary(endpoint[j])) + q(n))
        return edge

    def test_E7_odd_ratio_and_bounded_synthetic_relation_retain_old_failed_equality(self):
        retained = self.obs.retained
        bounds = retained["edges"]["P/TopAbs_EDGE/7"]["parameter_range"]
        z0,z1 = (retained["vertices"][f"P/TopAbs_VERTEX/{idx}"][2] for idx in (6,7))
        ratio = abs(q(z1)-q(z0))/(q(bounds[1])-q(bounds[0]))
        self.assertEqual(ratio,Fraction(112589990684256,112589990684269))
        self.assertNotEqual(q(float(ratio)),ratio)
        bundle=self.obs.make_parent()
        face=bundle["faces_by_path"]["P/face/0.0.1"]
        e7=next(row for row in face["coedges"] if row["handle"].group=="P/TopAbs_EDGE/7")
        self.assertEqual(e7["curve3d"]["bounds"],vector(bounds))
        self.assertEqual(e7["curve3d"]["values"],
                         [vector(x) for x in retained["edges"]["P/TopAbs_EDGE/7"]["curve_endpoints_mm"]])
        actual_bounds_model=subject.certify_coedge(bundle["owner"],face,e7,self.obs)["corroboration"]
        self.assertFalse(actual_bounds_model["v2_exact_slope"])
        self.assertGreater(actual_bounds_model["max_affine_squared_mm2"],0.)

        shifted = self.translated_native_line((2**-30,0.,0.))
        proof = self.certify(shifted)
        self.assertEqual(proof["start_xyz"],tuple(map(q,point(self.edge["vertices"][0]["xyz"]))))
        relation = proof["corroboration"]
        self.assertFalse(relation["v2_exact_intercept"])
        self.assertTrue(relation["v2_exact_slope"])
        self.assertEqual(relation["max_affine_squared_mm2"],Fraction(1,2**60))
        self.assertEqual(len(relation["endpoint_checks"]),2)
        for end in relation["endpoint_checks"]:
            self.assertEqual(len(end["pairs"]),9)
            self.assertTrue(all(pair["bounded"] for pair in end["pairs"]))
            self.assertTrue(any(not pair["exact"] for pair in end["pairs"]))
            self.assertEqual({tuple(pair["quantities"]) for pair in end["pairs"]},
                             {(a,b) for idx,a in enumerate("UCNSX") for b in "UCNSX"[idx+1:]
                              if set((a,b)) & {"C","N","X"}})
        changed_value=deepcopy(self.edge)
        native_end=changed_value["curve3d"]["values"][1]
        native_end[0]=scalar(nextafter(binary(native_end[0]),inf))
        relation=self.certify(changed_value)["corroboration"]
        self.assertEqual(relation["max_affine_squared_mm2"],0.)
        self.assertTrue(any(not all(end["v2_native_value_component_exact"])
                            for end in relation["endpoint_checks"]))

    def test_squared_norm_uses_inclusive_limit_and_rejects_componentwise_only_check(self):
        cap = nextafter(193.25,inf)-193.25
        edge = self.translated_native_line((cap,0.,0.))
        edge["tolerance"] = scalar(cap)
        boundary = self.certify(edge)["corroboration"]
        self.assertEqual(boundary["max_affine_squared_mm2"],q(cap)**2)
        self.assertEqual(boundary["threshold_mm"],q(cap))
        over = self.translated_native_line((cap,cap,0.))
        over["tolerance"] = scalar(cap)
        with self.assertRaises(ValueError):
            self.certify(over)
        too_far = self.translated_native_line((2e-6,0.,0.))
        too_far["tolerance"] = scalar(.01)
        for v in too_far["vertices"]:
            v["tolerance"] = scalar(.01)
        previous = self.face["face_tolerance"]
        try:
            self.face["face_tolerance"] = scalar(.01)
            with self.assertRaises(ValueError):
                self.certify(too_far)
        finally:
            self.face["face_tolerance"] = previous

    def test_tolerance_minimum_zero_missing_negative_nonfinite_and_vertex_cap(self):
        changed = self.translated_native_line((2**-30,0.,0.))
        for kind,value in (("edge",0.),("vertex",0.),("face",0.),("edge",-1.),
                           ("vertex",2**-31),("edge-missing",None),("vertex-missing",None),
                           ("edge-nonfinite",None)):
            with self.subTest(kind=kind,value=value), self.assertRaises(ValueError):
                edge = deepcopy(changed)
                original = self.face["face_tolerance"]
                try:
                    if kind=="edge":
                        edge["tolerance"]=scalar(value)
                    elif kind=="vertex":
                        edge["vertices"][0]["tolerance"]=scalar(value)
                    elif kind=="face":
                        self.face["face_tolerance"]=scalar(value)
                    elif kind=="edge-missing":
                        edge.pop("tolerance")
                    elif kind=="vertex-missing":
                        edge["vertices"][0].pop("tolerance")
                    else:
                        edge["tolerance"]={"bits":"7ff0000000000000","hex":"inf","ratio":[1,1]}
                    self.certify(edge)
                finally:
                    self.face["face_tolerance"] = original
        exact = deepcopy(self.edge)
        exact["tolerance"]=scalar(0.)
        self.assertEqual(self.certify(exact)["corroboration"]["threshold_mm"],0.)

    def test_matched_native_vertex_identity_does_not_excuse_missing_raw_samples(self):
        for key in ("values","parameterization"):
            edge=deepcopy(self.edge)
            edge["curve3d"].pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.certify(edge)


class CollectorContract(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.out=self.root/"fresh"
        self.obs=FixtureObserver()
        self.records={"selected_brep":self.obs.raw,"archived_census":self.obs.retained}
        self.input=self.enterContext(patch.object(subject,"verify_inputs",return_value=self.records))
        self.runtime=self.enterContext(patch.object(subject,"verify_runtime",return_value={
            "synthetic_fixture":True,"python":"3.11.15","thread_count":1}))
        self.load=self.enterContext(patch.object(subject,"load_native",return_value=self.obs))

    def terminal(self):
        return json.loads((self.out/"manifest.json").read_bytes())

    def unsuitable(self, case, alter):
        self.out=self.out.with_name(case)
        self.obs.bundles[case] = self.obs.make_parent() if case=="P" else self.obs.make_bundle(case)
        alter(self.obs.bundles[case])
        self.assertEqual(subject.run(self.out),1)
        self.assertFalse(self.terminal()["local_trim_qualified"])

    def test_complete_synthetic_path_uses_one_p_owner_and_all_twenty_four_classifications(self):
        code=subject.run(self.out)
        terminal=self.terminal()
        self.assertEqual(code,0,terminal.get("error"))
        self.assertEqual(self.obs.case_calls,list(CASES))
        self.assertEqual([k for k in self.obs.case_calls if k=="P"],["P"])
        self.assertEqual(len(self.obs.witness_calls),24)
        self.assertTrue(terminal["local_trim_qualified"])
        self.assertEqual(terminal["qualified_controls"],list(CONTROL_NAMES))
        self.assertEqual(terminal["qualified_edges"],["E5","E6"])
        self.assertFalse(terminal["eligible_final_verdict"])
        self.assertIsNone(terminal["historical_first_vertex_xyz_mm"])
        self.assertIsNone(terminal["historical_boolean_ancestry"])
        self.assertEqual(terminal["comparison_069"]["E5_whole_face_residual_mm"],3.)
        self.assertEqual(terminal["comparison_069"]["E6_whole_face_residual_mm"],0.)

    def test_notch_and_overlap_retain_specific_witness_despite_central_membership(self):
        for name,expected in (("notch",["OUT","OUT"]),("overlap",["IN","IN"])):
            with self.subTest(name=name):
                proof=subject.evaluate_case(self.obs.make_bundle(name),self.obs,Mock())
                self.assertTrue(proof["qualified"])
                self.assertFalse(proof["strip_qualified"])
                self.assertEqual(proof["substrip_witness_states"],expected)
                self.assertTrue(proof["crossing_segments"])

    def test_negative_control_may_not_qualify_from_arbitrary_error(self):
        for name in ("off-plane","reversed"):
            with self.subTest(name=name):
                bundle=self.obs.make_bundle(name)
                bundle["error"]="unsupported synthetic condition"
                with self.assertRaises(ValueError):
                    subject.evaluate_case(bundle,self.obs,Mock())

    def test_offplane_and_reversed_controls_require_specific_native_gate_evidence(self):
        for name in ("off-plane","reversed"):
            with self.subTest(name=name):
                bundle=self.obs.make_bundle(name)
                proof=subject.evaluate_case(bundle,self.obs,Mock())
                self.assertTrue(proof["qualified"])
                self.assertFalse(proof["strip_qualified"])
                self.assertEqual(proof["native_query_count"],0)
                self.assertEqual(set(proof["rejection_codes"]),
                    {"offset-support","different-shared-edge"} if name=="off-plane"
                    else {"opposite-normal","same-directed-use"})

    def test_missing_or_duplicate_wire_members_and_oriented_aliases_deny(self):
        for defect in ("missing","duplicate","closed-gap","duplicate-wire","UV gap even when corroborated"):
            with self.subTest(defect=defect):
                bundle=self.obs.make_bundle("stepped")
                face=next(iter(bundle["faces_by_path"].values()))
                if defect=="missing":
                    face["coedges"].pop()
                elif defect=="duplicate":
                    face["coedges"].append(face["coedges"][0])
                elif defect=="closed-gap":
                    face["coedges"][-1]["vertices"][-1]["xyz"][-1]=scalar(141.02)
                elif defect=="UV gap even when corroborated":
                    e=face["coedges"][-1]
                    # Move the analytic UV trim a tiny amount parallel to the edge.
                    # Update rounded reports consistently, leaving original 3D and owned endpoints.
                    coord=next(j for j,x in enumerate(e["curve2d"]["direction"]) if binary(x)==0.)
                    delta=2**-30
                    row=e["curve2d"]
                    row["origin"][coord]=scalar(q(binary(row["origin"][coord]))+q(delta))
                    for uv,xyz in zip(row["values"],e["surface_values"]):
                        uv[coord]=scalar(q(binary(uv[coord]))+q(delta))
                        chartaxis=point(face["chart"][("u_axis","v_axis")[coord]])
                        for j,direction in enumerate(chartaxis):
                            xyz[j]=scalar(q(binary(xyz[j]))+q(direction)*q(delta))
                else:
                    face["wire_inventory"].append(deepcopy(face["wire_inventory"][0]))
                with self.assertRaises(ValueError):
                    subject.evaluate_case(bundle,self.obs,Mock())

    def test_coordinate_copy_is_not_a_shared_topological_edge(self):
        bundle=self.obs.make_bundle("stepped")
        edge=bundle["edges"]["stepped"]
        upper=bundle["faces_by_path"][edge["upper_face_path"]]
        match=next(e for e in upper["coedges"] if e["path"]==edge["seam_paths"]["upper"])
        replacement=Ticket("coincident copy",match["handle"].orientation)
        self.obs.binding[(bundle["owner"],match["path"])]=replacement
        match.update(handle=replacement,adaptor_edge=replacement,adaptor_3d_edge=replacement)
        with self.assertRaises(ValueError):
            subject.evaluate_case(bundle,self.obs,Mock())

    def test_native_state_flags_packing_and_clearance_are_all_mandatory(self):
        classify=self.obs.classify
        for defect in ("ON","UNKNOWN","wrong-OUT","no-wires","missing-no-wires","missing-rejected",
                       "rejected-IN","packing","gap-option","clearance","after-state"):
            with self.subTest(defect=defect):
                self.out=self.root/defect
                if defect == "clearance":
                    bundle = self.obs.make_bundle("stepped")
                    for face in bundle["faces_by_path"].values():
                        face["face_tolerance"] = scalar(.06)
                    self.obs.bundles["stepped"] = bundle
                def changed(face,uv,**kw):
                    raw=classify(face,uv,**kw)
                    if defect in ("ON","UNKNOWN","wrong-OUT"):
                        raw["state"]=defect if defect!="wrong-OUT" else "OUT" if raw["state"]=="IN" else "IN"
                    elif defect=="no-wires":
                        raw["no_wires"]=True
                    elif defect=="missing-no-wires":
                        raw.pop("no_wires")
                    elif defect=="missing-rejected":
                        raw.pop("rejected")
                    elif defect=="rejected-IN":
                        raw["rejected"]=raw["state"]=="IN"
                    elif defect=="packing":
                        raw["packed_uv"][1]=scalar(0.)
                    elif defect=="gap-option":
                        raw["gap_check_tol"]=0.
                    elif defect!="clearance":
                        raw["after"]["state"]["observation_stable"]=False
                    return raw
                with patch.object(self.obs,"classify",side_effect=changed):
                    self.assertEqual(subject.run(self.out),1)
                self.assertFalse(self.terminal()["local_trim_qualified"])
                self.obs.bundles.pop("stepped",None)

        self.out=self.root/"allowed-rejected-OUT"
        def bounded_out(face,uv,**kw):
            raw=classify(face,uv,**kw)
            raw["rejected"]=raw["state"]=="OUT"
            return raw
        with patch.object(self.obs,"classify",side_effect=bounded_out):
            code=subject.run(self.out)
        self.assertEqual(code,0,self.terminal().get("error"))
        self.assertTrue(self.terminal()["local_trim_qualified"])

    def test_whole_p_roster_and_source_binding_fail_before_target_qualification(self):
        for defect in ("missing-edge","missing-face","missing-owner-occurrence","bad-source","bad-state",
                       "otherwise-coherent-range","otherwise-bounded-Value","source-tolerance-drift"):
            with self.subTest(defect=defect):
                self.out=self.root/"fresh"
                original=deepcopy(self.obs.retained["edges"]["P/TopAbs_EDGE/7"])
                original_flags=deepcopy(self.obs.retained["before"]["state"]["flags"])
                changed_bits=[]
                changed_path=None
                def mutate(g):
                    nonlocal changed_path
                    if defect=="missing-edge":
                        g["edges"].pop("E6")
                    elif defect=="missing-face":
                        g["faces_by_path"].pop("P/face/0.0.0")
                    elif defect=="missing-owner-occurrence":
                        g["owner_inventory"].pop()
                    elif defect=="bad-source":
                        g["source_brep_sha256"]="0"*64
                    elif defect=="bad-state":
                        g["after"]["state"]["flags"]=[]
                    else:
                        f=g["faces_by_path"]["P/face/0.0.1"]
                        e=next(row for row in f["coedges"] if row["handle"].group=="P/TopAbs_EDGE/7")
                        native=e["curve3d"]
                        changed_path=e["path"]
                        if defect=="source-tolerance-drift":
                            self.assertEqual(e["tolerance"],scalar(1.5e-7))
                            e["tolerance"]=scalar(1.4e-7)
                            changed_bits.append(e["tolerance"]["bits"])
                        elif defect=="otherwise-coherent-range":
                            # Translate the native parameter and compensate the
                            # line origin, preserving direction and Value evidence.
                            shift=Fraction(1,8)
                            for key in ("bounds","directed_bounds"):
                                native[key]=[scalar(q(binary(x))+shift) for x in native[key]]
                            native["origin"]=[scalar(q(x)-shift*q(d)) for x,d in zip(
                                point(native["origin"]),point(native["direction"]))]
                            changed_bits.extend(x["bits"] for x in native["bounds"])
                        else:
                            z=native["values"][0][2]
                            native["values"][0][2]=scalar(nextafter(binary(z),inf))
                            changed_bits.append(native["values"][0][2]["bits"])
                        # This is a source-comparison failure, not a failed
                        # v3 numerical corroboration of the altered observation.
                        subject.certify_coedge(g["owner"],f,e,self.obs)
                self.unsuitable("P",mutate)
                self.assertFalse(self.terminal()["qualified_edges"])
                self.assertEqual(self.obs.retained["edges"]["P/TopAbs_EDGE/7"],original)
                self.assertEqual(self.obs.retained["before"]["state"]["flags"],original_flags)
                if changed_bits:
                    emitted=self.obs.emissions[-1]
                    raw=json.loads(gzip.decompress((self.out/emitted["path"]).read_bytes()))
                    face=raw["faces_by_path"]["P/face/0.0.1"]
                    recorded=next(row for row in face["coedges"] if row["path"]==changed_path)
                    observed=recorded["curve3d"]
                    if defect=="source-tolerance-drift":
                        bits=[recorded["tolerance"]["bits"]]
                    elif defect=="otherwise-coherent-range":
                        bits=[x["bits"] for x in observed["bounds"]]
                    else:
                        bits=[observed["values"][0][2]["bits"]]
                    self.assertEqual(bits,changed_bits)
                self.out.rename(self.root/defect)

    def test_no_target_after_failed_control_and_raw_evaluation_is_durable(self):
        original=self.obs.classify

        def changed(face,uv,**kw):
            raw=original(face,uv,**kw)
            if face.group.startswith("notch"):
                raw["state"]="UNKNOWN"
            return raw
        with patch.object(self.obs,"classify",side_effect=changed):
            self.assertEqual(subject.run(self.out),1)
        self.assertNotIn("P",self.obs.case_calls)
        self.assertTrue(any("UNKNOWN" in gzip.decompress(f.read_bytes()).decode()
                            for f in self.out.glob("*.json.gz")))

    def test_emitted_bundle_survives_later_exception_with_exact_raw_receipt(self):
        observe=self.obs.observe_case
        def fail(*args,**kwargs):
            observe(*args,**kwargs)
            raise ValueError("synthetic failure after observation emission")
        with patch.object(self.obs,"observe_case",side_effect=fail):
            self.assertEqual(subject.run(self.out),1)
        row,=self.obs.emissions
        raw=(self.out/row["path"]).read_bytes()
        self.assertEqual(len(raw),row["bytes"])
        self.assertEqual(sha(raw),row["sha256"])
        self.assertFalse(self.terminal()["local_trim_qualified"])

    def journal_objects(self):
        rows = []
        for receipt in self.terminal()["files"].values():
            path = self.out / receipt["path"]
            if path.suffix != ".gz":
                continue
            data = path.read_bytes()
            self.assertEqual(len(data), receipt["bytes"])
            self.assertEqual(sha(data), receipt["sha256"])
            rows.append(json.loads(gzip.decompress(data)))
        return rows

    def test_returned_bundle_is_durable_before_evaluation_without_observer_emission(self):
        bundle = self.obs.make_bundle("stepped")
        face_path = next(iter(bundle["faces_by_path"]))

        def evaluation(*args):
            stored = [json.loads(gzip.decompress(p.read_bytes()))
                      for p in self.out.glob("*.json.gz")]
            complete = [row for row in stored if row.get("case") == "stepped"
                        and "owner_inventory" in row and "faces_by_path" in row]
            self.assertTrue(complete, "Full returned bundle must be on disk before evaluation")
            self.assertEqual([row["path"] for row in complete[0]["owner_inventory"]],
                             [row["path"] for row in bundle["owner_inventory"]])
            self.assertEqual(len(complete[0]["faces_by_path"][face_path]["coedges"]),
                             len(bundle["faces_by_path"][face_path]["coedges"]))
            raise ValueError("synthetic evaluation stop after durable return")

        with patch.object(self.obs, "observe_case", return_value=bundle), \
                patch.object(subject, "evaluate_case", side_effect=evaluation):
            self.assertEqual(subject.run(self.out), 1)
        self.assertIn("synthetic evaluation stop after durable return", self.terminal()["error"])
        self.assertTrue(self.journal_objects())

    def test_classifier_raw_receipts_survive_pre_and_post_snapshot_failures(self):
        for failure in ("invalid-before", "owner-after", "face-after"):
            with self.subTest(failure=failure):
                self.out = self.root / failure
                original_snapshot = self.obs.snapshot
                original_classify = self.obs.classify
                owner_after = False
                measured = None

                def snapshot_with_failure(handle):
                    nonlocal owner_after
                    if measured is not None:
                        if failure == "owner-after" or (failure == "face-after" and owner_after):
                            raise ValueError("synthetic independent post-snapshot failure")
                        owner_after = True
                    receipt = original_snapshot(handle)
                    if failure == "invalid-before" and handle in self.obs.face_rows:
                        receipt["state"]["observation_stable"] = False
                        receipt["state"]["error"] = "synthetic invalid starting face"
                    return receipt

                def measure(*args, **kwargs):
                    nonlocal measured
                    measured = original_classify(*args, **kwargs)
                    return measured

                with patch.object(self.obs, "snapshot", side_effect=snapshot_with_failure), \
                        patch.object(self.obs, "classify", side_effect=measure) as called:
                    self.assertEqual(subject.run(self.out), 1)
                journal = self.journal_objects()
                if failure == "invalid-before":
                    called.assert_not_called()
                    self.assertTrue(any(
                        row.get("queried_face_before", {}).get("state", {}).get("error")
                        == "synthetic invalid starting face" for row in journal))
                else:
                    called.assert_called_once()
                    self.assertTrue(any(
                        row.get("owner_before", {}).get("state")
                        and row.get("queried_face_before", {}).get("state")
                        and row.get("observation", {}).get("packed_uv") == measured["packed_uv"]
                        and row["observation"]["state"] == measured["state"]
                        for row in journal))
                self.assertFalse(self.terminal()["local_trim_qualified"])

    def test_source_and_runtime_gate_precede_native_loading(self):
        for guard in (self.input,self.runtime):
            with self.subTest(guard=guard):
                self.out=self.out.with_name(self.out.name+"x")
                guard.side_effect=ValueError("synthetic input/runtime denial")
                self.assertEqual(subject.run(self.out),1)
                self.load.assert_not_called()
                self.assertEqual(self.terminal()["status"],"failed")
                guard.side_effect=None

    def test_existing_output_does_not_overwrite_or_verify_inputs(self):
        self.out.mkdir()
        prior=self.out/"prior"
        prior.write_bytes(b"unchanged")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.input.assert_not_called()
        self.assertEqual(prior.read_bytes(),b"unchanged")


class ArchiveAndRetentionContract(unittest.TestCase):
    def test_member_path_size_sha_and_crc_are_checked(self):
        with TemporaryDirectory() as directory:
            dest=Path(directory)/"fixture.zip"
            raw=b"synthetic body bytes"
            path="retained/stage/body.brep"
            with ZipFile(dest,"w") as archive:
                archive.writestr(path,raw)
            pin=dict(member=path,bytes=len(raw),sha256=sha(raw))
            self.assertEqual(subject.verify_member(dest,pin),raw)
            for defect in ({"member":"../body.brep"},{"bytes":1},{"sha256":"0"*64}):
                with self.subTest(defect=defect),self.assertRaises(ValueError):
                    subject.verify_member(dest,{**pin,**defect})
            dest.write_bytes(dest.read_bytes().replace(raw,b"x"+raw[1:],1))
            with self.assertRaises(ValueError):
                subject.verify_member(dest,pin)

    def test_provider_summary_root_index_is_canonical_unique_and_content_checked(self):
        retained = Path("research/evidence/mechanical-pcb8-topology-069/attempt01")
        name = "result-index.json"
        raw = (retained / name).read_bytes()
        pin = {"member": name, "bytes": len(raw), "sha256": sha(raw)}
        self.assertEqual(subject.verify_member(retained / "provider-summary.zip", pin), raw)
        with TemporaryDirectory() as directory:
            dest = Path(directory) / "fixture.zip"
            with ZipFile(dest, "w") as archive:
                for entry in (name, "../" + name, "./" + name, "/" + name):
                    archive.writestr(entry, raw)
            for defect in ({"member": "../" + name}, {"member": "./" + name},
                           {"member": "/" + name}, {"bytes": len(raw) - 1}, {"sha256": "0" * 64}):
                with self.subTest(defect=defect), self.assertRaises(ValueError):
                    subject.verify_member(dest, {**pin, **defect})
            dest.write_bytes(dest.read_bytes().replace(raw, b"!" + raw[1:], 1))
            with self.assertRaises(ValueError):
                subject.verify_member(dest, pin)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with ZipFile(dest, "w") as archive:
                    archive.writestr(name, raw)
                    archive.writestr(name, raw)
            with self.assertRaises(ValueError):
                subject.verify_member(dest, pin)

    def test_physical_reserve_and_deduplicated_bytes_preserve_prior_partial(self):
        with TemporaryDirectory() as directory:
            out=Path(directory)
            store=subject.EvidenceStore(out,stored_limit=512,terminal_reserve=192)
            a=store.retain_bytes("prior.brep",b"a"*256)
            self.assertEqual(store.retain_bytes("prior.brep",b"a"*256),a)
            with self.assertRaises(ValueError):
                store.retain_bytes("limited.brep",b"b"*65)
            store.finish({"status":"failed"})
            self.assertLessEqual(sum(x.stat().st_size for x in out.iterdir()),512)
            self.assertEqual((out/"prior.brep").read_bytes(),b"a"*256)

    def test_expansion_limit_rejects_tiny_but_overexpanded_gzip(self):
        with TemporaryDirectory() as directory:
            out=Path(directory)
            store=subject.EvidenceStore(out,stored_limit=4096,terminal_reserve=256,
                                        expanded_case_limit=128,expanded_total_limit=512)
            store.retain_bytes("prior.brep",b"receipt")
            with self.assertRaises(ValueError):
                store.retain_report("large.json.gz",{"sample":"a"*256},case="fixture")
            self.assertFalse((out/"large.json.gz").exists())
            self.assertEqual((out/"prior.brep").read_bytes(),b"receipt")

    def test_manifest_overflow_cannot_publish_a_truncated_success(self):
        with TemporaryDirectory() as directory:
            out=Path(directory)
            store=subject.EvidenceStore(out,stored_limit=1024,terminal_reserve=192)
            store.retain_bytes("prior.brep",b"receipt")
            store.finish({"status":"diagnostic-completed","oversized":"x"*600})
            final=(out/"manifest.json").read_bytes()
            self.assertEqual(json.loads(final)["status"],"failed")
            self.assertLessEqual(len(final),192)
            self.assertEqual((out/"prior.brep").read_bytes(),b"receipt")
