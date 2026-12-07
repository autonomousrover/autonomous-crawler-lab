"""Pure synthetic contracts. No fixture measures OCP geometry."""
from copy import deepcopy
from importlib.machinery import ModuleSpec
from math import dist
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from experiments import mechanical_r2_pcb8_topology_069 as subject


CLIP = "band-0-entire-tray-intersection"
ORACLE = "band-0-oracle"
PROFILE = "foot-C20-window"
DIRECTIONS = (("L", "R"), ("R", "L"), ("U", "R"), ("R", "U"), ("L", "U"), ("U", "L"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def body_state(name):
    clip = name == CLIP
    return {
        "root_type": "TopAbs_COMPOUND",
        "placement": {"shape_type": "TopAbs_COMPOUND", "orientation": "TopAbs_Orientation.TopAbs_FORWARD",
                      "transform": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]},
        "free": True, "valid": True, "closed": True, "solid_count": 1, "observation_stable": True,
        "shells_closed": [True],
        "shape_counts": {"TopAbs_COMPOUND": 1, "TopAbs_SOLID": 1,
                         "TopAbs_SHELL": 1, "TopAbs_FACE": 10 if clip else 8,
                         "TopAbs_WIRE": 10 if clip else 8,
                         "TopAbs_EDGE": 48 if clip else 36,
                         "TopAbs_VERTEX": 96 if clip else 72},
        "flags": [True, [True, False, False, False, False, False, False]],
        "properties": {"bounds_mm": [[22., 193.25, 138.], [30., 201.25, 141.1]],
                       "volume_mm3": 169.384, "com_mm": [25., 199., 139.5],
                       "central_inertia_mm5": [[0.01, 0., 0.], [0., 0.01, 0.], [0., 0., 0.01]]},
    }


def face(id_, area, normal=1, identity=None):
    return {"id": id_, "identity": identity or id_, "handle": object(),
            "surface_type": "GeomAbs_Plane", "plane_z_mm": 141., "outward_normal": [0., 0., float(normal)],
            "area_mm2": area, "valid": True}


def result(area=0.):
    return {"completed": True, "valid": True, "dimension": 2 if area else -1,
            "shape_counts": {"TopAbs_COMPOUND": 1, **({"TopAbs_FACE": 1} if area else {})},
            "area_mm2": area, "brep": repr(("synthetic", area)).encode()}


class ArchiveContract(unittest.TestCase):
    def make_packet(self, defect=None):
        dest = Path(self.enterContext(TemporaryDirectory())) / "fixture.zip"
        pins, ops = {}, {}
        with ZipFile(dest, "w") as z:
            for name in (CLIP, ORACLE):
                raw = name.encode()
                brep = {"member": name + ".brep", "path": name + ".brep",
                        "bytes": len(raw), "sha256": sha(raw)}
                state = body_state(name)
                state["sha256"] = brep["sha256"]
                state["brep"] = {"bytes": brep["bytes"], "sha256": brep["sha256"],
                                 "receipt": {k: brep[k] for k in ("path", "bytes", "sha256")}}
                if defect == "state-link" and name == CLIP:
                    state["brep"]["receipt"]["sha256"] = "0" * 64
                json_raw = json.dumps(state).encode()
                state_raw = gzip.compress(json_raw, mtime=0)
                receipt = {"member": name + ".json.gz", "path": name + ".json.gz",
                           "bytes": len(state_raw), "sha256": sha(state_raw),
                           "expanded_bytes": len(json_raw), "expanded_sha256": sha(json_raw)}
                z.writestr(brep["member"], raw)
                z.writestr(receipt["member"], state_raw)
                pins[name] = {"brep": brep, "result": receipt}
                ops[name] = {k: {n: v for n, v in r.items() if n != "member"}
                             for k, r in pins[name].items()}
        if defect == "extra":
            pins["unexpected"] = deepcopy(pins[CLIP])
        if defect == "digest":
            pins[CLIP]["brep"]["sha256"] = "0" * 64
            ops[CLIP]["brep"]["sha256"] = "0" * 64
        if defect == "expanded":
            pins[CLIP]["result"]["expanded_bytes"] += 1
            ops[CLIP]["result"]["expanded_bytes"] += 1
        if defect == "bad-crc":
            contents = dest.read_bytes()
            original = CLIP.encode()
            pos = contents.index(original + b"PK")
            dest.write_bytes(contents[:pos] + b"x" + contents[pos + 1:])
        return dest, pins, ops

    def test_only_selected_records_and_their_actual_bytes_are_returned(self):
        path, pins, ops = self.make_packet()
        found = subject.verify_recorded_pair(path, pins, ops)
        self.assertEqual(set(found), {CLIP, ORACLE})
        self.assertEqual(found[CLIP]["brep"], CLIP.encode())
        self.assertEqual(found[ORACLE]["archived_state"]["shape_counts"]["TopAbs_FACE"], 8)

    def test_false_member_or_broken_archive_state_provenance_denies_preflight(self):
        for defect in ("extra", "digest", "expanded", "state-link", "bad-crc"):
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                subject.verify_recorded_pair(*self.make_packet(defect))


class ReadbackContract(unittest.TestCase):
    def setUp(self):
        self.original = body_state(CLIP)
        self.raw = b"synthetic archived bytes"

    def compare(self, new=None, raw=None):
        return subject.compare_readback(self.original, self.original if new is None else new, self.raw,
                                        self.raw if raw is None else raw)

    def test_toleranced_properties_and_exact_readback_state_are_distinct(self):
        near = deepcopy(self.original)
        near["properties"]["com_mm"][0] += 0.00001
        self.assertTrue(self.compare(near)["historically_comparable"])
        for key, vals in {
            "flags": [], "placement": [[1, 0, 0, 1]], "shape_counts": {},
            "orientation": "TopAbs_REVERSED", "root_type": "TopAbs_SOLID", "free": False,
        }.items():
            with self.subTest(key=key):
                proof = self.compare({**self.original, key: vals})
                self.assertTrue(proof["strict_properties"])
                self.assertFalse(proof["historically_comparable"])
        self.assertFalse(self.compare({})["historically_comparable"])
        proof = self.compare(raw=b"different serialization")
        self.assertTrue(proof["strict_properties"])
        self.assertFalse(proof["historically_comparable"])

    def test_tensor_metric_is_mandatory_and_nonfinite_values_deny(self):
        for value in (0.010001, float("nan")):
            with self.subTest(value=value):
                bad = deepcopy(self.original)
                bad["properties"]["central_inertia_mm5"][0][0] = value
                self.assertFalse(self.compare(bad)["historically_comparable"])


class CapSetContract(unittest.TestCase):
    def setUp(self):
        self.adapter = Mock()
        self.adapter.cut_faces.return_value = result()
        self.adapter.common_faces.return_value = result()
        self.adapter.snapshot.side_effect = lambda h: (
            {"synthetic": "stable", "observation_stable": True}, b"synthetic state")
        self.keep = Mock()

    def sets(self, label):
        if label == "actual":
            return {"L": [face("l", 54.64)], "R": [face("r", 54.64)],
                    "U": [face("u", 54.64, -1)]}
        bounds = {"positive_tiled": ((0., 1.), (1., 2.)), "negative_partial": ((0., 1.),),
                  "negative_shift": ((.25, 1.25), (1.25, 2.25)),
                  "negative_overlap": ((0., 1.25), (1., 2.))}
        def tile(id_, span, normal):
            x0, x1 = span
            return {**face(id_, 2. * (x1 - x0), normal),
                    "bounds_mm": [[x0, 0., 141.], [x1, 2., 141.]],
                    "outer_loop_xyz_mm": [[x0, 0., 141.], [x1, 0., 141.],
                                          [x1, 2., 141.], [x0, 2., 141.]],
                    "inner_loops_xyz_mm": []}
        return {"L": [tile("l", (0., 2.), 1)], "R": [tile("r", (0., 2.), 1)],
                "U": [tile(f"u{i}", span, -1) for i, span in enumerate(bounds[label])]}

    def observe(self, label="actual", sets=None):
        return subject.observe_cap_sets(label, self.sets(label) if sets is None else sets,
                                         self.adapter, self.keep)

    def test_every_source_member_is_cut_against_complete_target_and_persisted(self):
        sets = self.sets("positive_tiled")
        proof = self.observe("positive_tiled", sets)
        self.assertTrue(proof["control_qualified"])
        expected = [(a["handle"], tuple(b["handle"] for b in sets[target]))
                    for source, target in DIRECTIONS for a in sets[source]]
        self.assertEqual([c.args for c in self.adapter.cut_faces.call_args_list], expected)
        self.assertEqual(self.adapter.common_faces.call_args.args,
                         tuple(x["handle"] for x in sets["U"]))
        self.assertEqual(self.keep.call_count, len(expected) + 1)

    def test_expected_negative_controls_measure_all_directions_and_tile_overlaps(self):
        for label, residuals, overlap in (
            ("negative_partial", [0, 0, 0, 2, 2, 0], 0),
            ("negative_shift", [0, 0, 0, .5, .5, .5, 0, .5], 0),
            ("negative_overlap", [0] * 8, .5),
        ):
            with self.subTest(label=label):
                self.adapter.cut_faces.reset_mock()
                self.adapter.common_faces.reset_mock()
                self.adapter.cut_faces.side_effect = [result(x) for x in residuals]
                self.adapter.common_faces.return_value = result(overlap)
                observed = self.observe(label)
                self.assertTrue(observed["control_qualified"])
                self.assertFalse(observed["sets_equal_and_disjoint"])
                self.assertEqual(self.adapter.cut_faces.call_count, len(residuals))
                self.assertEqual(self.adapter.common_faces.call_count, 0 if label == "negative_partial" else 1)

    def test_wrong_native_control_geometry_cannot_qualify_on_matching_area(self):
        sets = self.sets("positive_tiled")
        for patch_ in (
            {"bounds_mm": [[1.25, 0., 141.], [2.25, 2., 141.]]},
            {"outer_loop_xyz_mm": [[1., 0., 141.], [2., 0., 141.], [1., 2., 141.]]},
        ):
            with self.subTest(patch_=patch_), self.assertRaises(ValueError):
                self.observe("positive_tiled", {**sets, "U": [sets["U"][0], {**sets["U"][1], **patch_}]})
        self.adapter.cut_faces.assert_not_called()

    def test_wrong_shift_directions_fail_with_same_residual_count_and_sum(self):
        self.adapter.cut_faces.side_effect = [result(v) for v in (.5, .5, 0, .5, 0, 0, .5, 0)]
        self.assertFalse(self.observe("negative_shift")["control_qualified"])
        self.assertEqual(self.keep.call_count, 9)

    def test_actual_caps_require_plane_normal_and_coherent_empty_topology(self):
        self.assertTrue(self.observe()["sets_equal_and_disjoint"])
        for defect in ({"outward_normal": [0., 0., 1.]}, {"surface_type": "GeomAbs_Cylinder"},
                       {"plane_z_mm": 140.}):
            with self.subTest(defect=defect):
                sets = self.sets("actual")
                sets["U"][0].update(defect)
                with self.assertRaises(ValueError):
                    self.observe(sets=sets)
        self.adapter.cut_faces.return_value = {
            **result(), "shape_counts": {"TopAbs_COMPOUND": 1, "TopAbs_FACE": 1},
        }
        self.assertFalse(self.observe()["sets_equal_and_disjoint"])

    def test_shifted_cap_cannot_pass_by_equal_scalar_area(self):
        self.adapter.cut_faces.side_effect = [result(v) for v in (0, 0, .5, .5, .5, .5)]
        self.assertFalse(self.observe()["sets_equal_and_disjoint"])
        self.assertEqual(self.keep.call_count, 6)

    def test_rejects_missing_members_and_aliases_including_reference_alias(self):
        for defect in ("missing", "duplicate", "reference-alias"):
            with self.subTest(defect=defect):
                sets = self.sets("actual")
                if defect == "missing":
                    sets["U"] = []
                elif defect == "duplicate":
                    sets["U"].append(sets["U"][0])
                else:
                    sets["R"][0]["identity"] = sets["L"][0]["identity"]
                with self.assertRaises(ValueError):
                    self.observe(sets=sets)
                self.adapter.cut_faces.assert_not_called()

    def test_no_result_unfinished_missing_brep_and_nonempty_point_deny_after_retention(self):
        for bad in (None, {**result(), "completed": False}, {**result(), "brep": None},
                    {**result(), "dimension": 0,
                     "shape_counts": {"TopAbs_COMPOUND": 1, "TopAbs_VERTEX": 1}}):
            with self.subTest(bad=bad):
                self.keep.reset_mock()
                self.adapter.cut_faces.return_value = bad
                self.assertFalse(self.observe()["sets_equal_and_disjoint"])
                self.assertGreater(self.keep.call_count, 0)

    def test_restored_endpoint_mutation_denies_even_with_empty_results(self):
        self.adapter.snapshot.side_effect = None
        self.adapter.snapshot.side_effect = (
            lambda h: ({"synthetic": "state", "observation_stable": True},
                       str(self.adapter.cut_faces.call_count).encode()))
        self.assertFalse(self.observe()["sets_equal_and_disjoint"])
        self.assertGreater(self.keep.call_count, 0)

    def test_equal_failed_snapshots_are_retained_before_rejecting_native_queries(self):
        for defect in ({"observation_stable": False}, {"error": "synthetic getter failure"}):
            with self.subTest(defect=defect):
                self.keep.reset_mock()
                self.adapter.cut_faces.reset_mock()
                bad = {"observation_stable": True, **defect}
                raw = b"synthetic retained failed snapshot"
                self.adapter.snapshot.side_effect = lambda _handle: (bad, raw)
                self.assertFalse(self.observe()["sets_equal_and_disjoint"])
                self.adapter.cut_faces.assert_not_called()
                self.adapter.common_faces.assert_not_called()
                self.assertTrue(any(
                    endpoint == {"state": bad, "brep": raw}
                    for call_ in self.keep.call_args_list for endpoint in call_.args[0]["before"]))

    def test_short_leaf_cannot_loosen_fixed_cap_area_tolerance(self):
        sets = self.sets("actual")
        sets["U"][0]["area_mm2"] += 0.000001
        self.assertFalse(self.observe(sets=sets)["sets_equal_and_disjoint"])
        self.assertEqual(self.adapter.cut_faces.call_count, 6)


# Synthetic occurrence model for the collector orchestration tests.
L_XY = ((22., 193.25), (26.1, 193.25), (26.1, 195.65),
        (30., 195.65), (30., 201.25), (22., 201.25))
NORMALS = ((0., -1., 0.), (1., 0., 0.), (0., -1., 0.),
           (1., 0., 0.), (0., 1., 0.), (-1., 0., 0.))
INTERVALS = ((138., 141.), (141., 141.1))
BODY_CALLS = (
    ("parent.clip-minus-oracle", "cut", "P", "O"),
    ("parent.oracle-minus-clip", "cut", "O", "P"),
    ("lo.actual", "common", "P", "Wlo"),
    ("lo.missing", "cut", "Elo", "Alo"),
    ("lo.extra", "cut", "Alo", "Elo"),
    ("hi.actual", "common", "P", "Whi"),
    ("hi.missing", "cut", "Ehi", "Ahi"),
    ("hi.extra", "cut", "Ahi", "Ehi"),
)


def polygon_at(z):
    return [[x, y, z] for x, y in L_XY]


def synthetic_census(name, role, interval, split=False):
    """Owned world-space evidence fixture, independent of native CAD."""
    z0, z1 = interval
    vertices, edges, faces = {}, {}, []

    def polygon_face(suffix, points, normal, area=None):
        id_ = f"{role}/{suffix}"
        vertex_ids = [f"{role}/v/{x}/{y}/{z}" for x, y, z in points]
        vertices.update(zip(vertex_ids, points))
        uses = []
        for a, b in zip(vertex_ids, [*vertex_ids[1:], vertex_ids[0]]):
            ends = sorted((a, b))
            edge = "|".join(ends)
            edges[edge] = {"endpoints": ends, "curve_type": "GeomAbs_Line",
                           "length_mm": dist(vertices[a], vertices[b])}
            uses.append({"edge": edge, "direction": 1 if a == ends[0] else -1})
        xyz = ([points[0][0] + .5, 197., points[0][2]] if area is not None else
               [(a + b + c + d) / 4. for a, b, c, d in zip(points[0], points[1], points[-2], points[-1])])
        if area is not None:
            xyz[0] = 24.
        plane = sum(x * n for x, n in zip(points[0], normal))
        row = {"id": id_, "identity": id_, "handle": id_, "owner": role,
               "path": [role, id_], "surface_type": "GeomAbs_Plane", "plane_offset_mm": plane,
               "regular_uv": [0.1, 0.1], "regular_xyz_mm": xyz, "outward_normal": list(normal),
               "geometric_normal": list(normal), "orientation": "TopAbs_FORWARD",
               "outer_loop_xyz_mm": points, "inner_loops_xyz_mm": [],
               "bounds_mm": [list(map(min, zip(*points))), list(map(max, zip(*points)))],
               "z_span_mm": [min(x[2] for x in points), max(x[2] for x in points)],
               "vertex_ids": vertex_ids, "edge_uses": uses, "valid": True}
        if area is not None:
            row.update(plane_z_mm=points[0][2], area_mm2=area)
        faces.append(row)

    split_walls = {0, 2} if split else set()
    for i, (xy, q, n) in enumerate(zip(L_XY, (*L_XY[1:], L_XY[0]), NORMALS)):
        spans = INTERVALS if i in split_walls else (interval,)
        for j, (lo, hi) in enumerate(spans):
            right_joint = [[*q, 141.]] if (i + 1) % len(L_XY) in split_walls else []
            left_joint = [[*xy, 141.]] if (i - 1) % len(L_XY) in split_walls else []
            polygon_face(f"wall-{i}-{j}",
                         [[*xy, lo], [*q, lo], *right_joint, [*q, hi], [*xy, hi], *left_joint], n)
    polygon_face("bottom", list(reversed(polygon_at(z0))), (0., 0., -1.), 54.64)
    polygon_face("top", polygon_at(z1), (0., 0., 1.), 54.64)
    return {"synthetic_fixture": True, "name": name, "owner": role,
            "vertices": vertices, "edges": edges, "faces": faces,
            "vertices_xyz_mm": list(vertices.values())}


def synthetic_geometry(parents):
    tickets = {}
    for role, interval, volume, origin in (
        ("P", (138., 141.1), 169.384, CLIP), ("O", (138., 141.1), 169.384, ORACLE),
        ("Wlo", INTERVALS[0], 192., "window"), ("Whi", INTERVALS[1], 6.4, "window"),
        ("Elo", INTERVALS[0], 163.92, "hexagon-extrusion"),
        ("Ehi", INTERVALS[1], 5.464, "hexagon-extrusion"),
        ("Alo", INTERVALS[0], 163.92, "lo.actual"), ("Ahi", INTERVALS[1], 5.464, "hi.actual"),
    ):
        parent = role in ("P", "O")
        handle = origin if parent else role
        raw = handle.encode()
        ticket_state = body_state(origin if parent else ORACLE)
        ticket_state["properties"]["bounds_mm"][0][2] = interval[0]
        ticket_state["properties"]["bounds_mm"][1][2] = interval[1]
        ticket_state["properties"]["volume_mm3"] = volume
        if not parent:
            ticket_state["properties"]["com_mm"][2] = sum(interval) / 2.
        tickets[role] = {"role": role, "handle": handle, "owner": handle,
                         "identity": role, "path": [role], "source": origin, "state": ticket_state,
                         "brep": raw, "brep_sha256": sha(raw), "interval": interval}
        if origin == "hexagon-extrusion":
            tickets[role]["profile_xy_mm"] = L_XY
    censuses = {"P": parents[CLIP], "O": parents[ORACLE],
                "Alo": synthetic_census("Alo", "Alo", INTERVALS[0]),
                "Ahi": synthetic_census("Ahi", "Ahi", INTERVALS[1])}
    caps = {f"{role}.{side}": [next(row for row in censuses[role]["faces"]
                                      if row["id"] == f"{role}/{side}")]
            for role in ("P", "Alo", "Ahi") for side in ("bottom", "top")}
    reference = {**face("R/ref", 54.64), "owner": "R", "path": ["R", "R/ref"],
                 "outer_loop_xyz_mm": polygon_at(141.), "inner_loops_xyz_mm": [],
                 "bounds_mm": [[22., 193.25, 141.], [30., 201.25, 141.]],
                 "source": "independent-frozen-hexagon"}
    events = []
    for id_, method, a, b in BODY_CALLS:
        args = (a, b)
        states = [{"state": deepcopy(tickets[k]["state"]), "brep": tickets[k]["brep"]} for k in args]
        row = {"id": id_, "method": method, "args": args, "before": states, "after": deepcopy(states)}
        if method == "common":
            target = tickets["Alo" if id_.startswith("lo") else "Ahi"]
            raw = target["brep"]
            row["result"] = {"completed": True, "valid": True, "dimension": 3, "closed": True,
                             "shape_counts": target["state"]["shape_counts"],
                             "volume_mm3": target["state"]["properties"]["volume_mm3"],
                             "brep": raw, "fingerprint": sha(raw)}
        else:
            empty = result()
            row["result"] = {**empty, "fingerprint": sha(empty["brep"])}
        events.append(row)
    return {"profile": PROFILE, "intervals": INTERVALS, "tickets": tickets, "censuses": censuses,
            "caps": caps, "reference": reference, "body_events": events,
            "transition": {"L": caps["Alo.top"], "U": caps["Ahi.bottom"], "R": [reference]}}


class CollectorContract(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "new"
        self.records = {name: {"brep": name.encode(), "archived_state": body_state(name)}
                        for name in (CLIP, ORACLE)}
        self.native = Mock()
        self.native.owns_occurrence.return_value = True
        self.native.decode.side_effect = {CLIP.encode(): CLIP, ORACLE.encode(): ORACLE}.__getitem__
        self.native.snapshot.side_effect = lambda name: (body_state(name), name.encode())
        self.native.census.side_effect = lambda name: {
            "synthetic_fixture": True, "name": name, "vertices_xyz_mm": [[22., 193.25, 141.]],
            "incidence": [{"vertex": "v", "edges": ["fixture-edge"], "faces": ["fixture-face"]}],
        }
        self.inputs = self.enterContext(patch.object(subject, "verify_inputs", return_value=self.records))
        # JSON-safe software fixture only. No native versions are measured here.
        self.runtime = self.enterContext(patch.object(subject, "verify_runtime", return_value={
            "synthetic_fixture": True, "python": "3.11.15",
            "packages": {"build123d": "0.13.0", "cadquery-ocp-novtk": "8.0.1.1.0"},
            "thread_env": {"MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
        }))
        self.loader = self.enterContext(patch.object(subject, "load_native", return_value=self.native))

    def successful_geometry(self, mutate=None):
        parents = {CLIP: synthetic_census(CLIP, "P", (138., 141.1), split=True),
                   ORACLE: synthetic_census(ORACLE, "O", (138., 141.1))}
        geometry = synthetic_geometry(parents)
        fixtures = CapSetContract()
        labels = ("positive_tiled", "negative_partial", "negative_shift", "negative_overlap")
        controls = {k: fixtures.sets(k) for k in labels}

        # Each synthetic control operand gets its own handle and registered geometric span.
        controls_by_handle = {}
        for name, sets in controls.items():
            for faces in sets.values():
                for item in faces:
                    controls_by_handle[item["handle"]] = (name, item)
        if mutate is not None:
            mutate(geometry, parents, controls)
        self.native.census.side_effect = parents.__getitem__
        self.native.build_face_controls.return_value = controls

        def simulated_cut(source, targets):
            if source not in controls_by_handle:
                return result()
            _name, actual = controls_by_handle[source]
            x0, x1 = (point[0] for point in actual["bounds_mm"])
            intervals = [controls_by_handle[target][1]["bounds_mm"] for target in targets]
            cover = x0
            covered = 0.
            for left, right in sorted((max(x0, a[0]), min(x1, b[0])) for a, b in intervals):
                if right > max(left, cover):
                    covered += right - max(left, cover)
                    cover = right
            return result(round(2. * (x1 - x0 - covered), 10))

        def simulated_common(left, right):
            if left not in controls_by_handle:
                return result()
            a, b = (controls_by_handle[h][1]["bounds_mm"] for h in (left, right))
            return result(2. * max(0., min(a[1][0], b[1][0]) - max(a[0][0], b[0][0])))

        def snapshot(handle):
            for ticket in geometry["tickets"].values():
                if handle == ticket["handle"]:
                    return deepcopy(ticket["state"]), ticket["brep"]
            return {"synthetic_face": True, "observation_stable": True}, b"synthetic stable face state"

        def build(clip, oracle, profile, intervals, *, emit):
            self.assertEqual((clip, oracle, profile, intervals), (CLIP, ORACLE, PROFILE, INTERVALS))
            receipts = [emit(row) for row in geometry["body_events"]]
            return {**geometry, "body_events": receipts}

        self.native.cut_faces.side_effect = simulated_cut
        self.native.common_faces.side_effect = simulated_common
        self.native.snapshot.side_effect = snapshot
        self.native.build_leaves.side_effect = build
        return geometry

    def test_complete_synthetic_path_requires_all_controls_and_actual_caps(self):
        self.successful_geometry()
        self.assertEqual(subject.run(self.out), 0, self.terminal())
        terminal = self.terminal()
        self.assertEqual(terminal["status"], "diagnostic-completed")
        self.assertTrue(terminal["continuity_qualified"])
        self.assertIs(terminal["eligible_final_verdict"], False)
        self.assertIsNone(terminal["historical_first_vertex_xyz_mm"])
        self.assertIsNone(terminal["historical_boolean_ancestry"])
        self.assertEqual(set(terminal["qualified_controls"]),
                         {"positive_tiled", "negative_partial", "negative_shift", "negative_overlap"})
        self.assertEqual(len(terminal["body_operations"]), 8)
        self.assertEqual(self.native.cut_faces.call_count, 36)
        self.assertEqual(self.native.common_faces.call_count, 3)

    def terminal(self):
        return json.loads((self.out / "manifest.json").read_text())

    def reject_geometry(self, cases):
        for name, mutate in cases.items():
            with self.subTest(name=name):
                self.out = self.out.with_name(name)
                self.successful_geometry(mutate)
                self.assertEqual(subject.run(self.out), 1)
                self.assertFalse(self.terminal()["continuity_qualified"])

    def test_body_roster_window_source_and_state_defects_deny(self):
        self.reject_geometry({
            "missing": lambda g, p, c: g["body_events"].pop(0),
            "duplicate": lambda g, p, c: g["body_events"].append(g["body_events"][0]),
            "reverse": lambda g, p, c: g["body_events"][0].update(args=("O", "P")),
            "wrong-owner": lambda g, p, c: g["tickets"]["Alo"].update(owner="P"),
            "wrong-source": lambda g, p, c: g["tickets"]["Wlo"].update(source="hexagon-extrusion"),
            "wrong-window": lambda g, p, c: g["tickets"]["Wlo"].update(interval=INTERVALS[1]),
            "wrong-profile": lambda g, p, c: g.update(profile="a-shifted-profile-index"),
            "wrong-volume": lambda g, p, c: g["body_events"][2]["result"].update(volume_mm3=163.9201),
            "mutated": lambda g, p, c: g["body_events"][2]["after"][0].update(brep=b"differs"),
            "wrong-digest": lambda g, p, c: g["body_events"][2]["result"].update(fingerprint="0" * 64),
        })

    def test_complete_caps_censuses_and_required_controls_cannot_be_omitted(self):
        self.reject_geometry({
            "missing-census": lambda g, p, c: g["censuses"].pop("Ahi"),
            "missing-cap": lambda g, p, c: g["caps"].pop("Ahi.top"),
            "wrong-cap-owner": lambda g, p, c: g["caps"]["Alo.bottom"][0].update(owner="O"),
            "outer-area": lambda g, p, c: g["caps"]["Ahi.top"][0].update(area_mm2=54.640001),
            "outer-normal": lambda g, p, c: g["caps"]["Ahi.top"][0].update(outward_normal=[0., 0., -1.]),
            "missing-tile": lambda g, p, c: g["caps"]["Ahi.top"].clear(),
            "hidden-hole": lambda g, p, c: g["caps"]["Ahi.top"][0]["inner_loops_xyz_mm"].append(
                [[23., 197., 141.1], [23.1, 197., 141.1], [23., 197.1, 141.1]]),
            "unknown-parent-seam": lambda g, p, c: p[CLIP]["vertices"].update(extra=[25., 195., 141.]),
            "unknown-leaf-event": lambda g, p, c: g["censuses"]["Ahi"]["vertices"].update(
                extra=[25., 195., 141.05]),
            "wrong-wall-sense": lambda g, p, c: p[CLIP]["faces"][0].update(outward_normal=[1., 0., 0.]),
            "missing-coedge": lambda g, p, c: p[CLIP]["faces"][0]["edge_uses"].pop(),
            "missing-control": lambda g, p, c: c.pop("negative_overlap"),
            "failed-control": lambda g, p, c: c["negative_shift"]["U"][0].update(
                plane_z_mm=140.),
        })

    def test_emitted_body_operations_survive_later_helper_exception(self):
        g = self.successful_geometry()
        receipts = []

        def fail_after_leaf(clip, oracle, profile, intervals, *, emit):
            for row in g["body_events"][:3]:
                receipts.append(emit(row))
            raise ValueError("synthetic failure after actual leaf")

        self.native.build_leaves.side_effect = fail_after_leaf
        self.assertEqual(subject.run(self.out), 1)
        self.assertEqual(len(receipts), 3)
        last = receipts[-1]
        self.assertEqual(last["id"], "lo.actual")
        raw = last["result_brep"]
        self.assertEqual(sha((self.out / raw["path"]).read_bytes()), raw["sha256"])
        self.assertFalse(self.terminal()["continuity_qualified"])

    def test_preflight_and_runtime_fail_before_loading_kernel_but_leave_receipt(self):
        for guard in (self.inputs, self.runtime):
            with self.subTest(guard=guard):
                self.out = self.out.with_name(self.out.name + "x")
                guard.side_effect = ValueError("synthetic gate failure")
                self.assertEqual(subject.run(self.out), 1)
                self.loader.assert_not_called()
                self.assertEqual(json.loads((self.out / "manifest.json").read_text())["status"], "failed")
                guard.side_effect = None

    def test_classification_sees_durable_both_parent_censuses_before_it_raises(self):
        self.successful_geometry()

        def classify(censuses):
            self.assertEqual(set(censuses), {CLIP, ORACLE})
            for name in (CLIP, ORACLE):
                path = self.out / f"{name}-census.json.gz"
                self.assertEqual(json.loads(gzip.decompress(path.read_bytes()))["name"], name)
            raise ValueError("synthetic seam failure")
        with patch.object(subject, "classify_censuses", side_effect=classify) as classify_call:
            self.assertEqual(subject.run(self.out), 1)
        classify_call.assert_called_once()
        self.native.build_leaves.assert_not_called()
        terminal = json.loads((self.out / "manifest.json").read_text())
        self.assertIsNone(terminal["historical_first_vertex_xyz_mm"])
        self.assertIsNone(terminal["historical_boolean_ancestry"])
        self.assertIs(terminal["eligible_final_verdict"], False)

    def test_readback_drift_is_inconclusive_and_blocks_leaf_queries(self):
        self.native.snapshot.side_effect = lambda name: (body_state(name), b"drift")
        self.assertEqual(subject.run(self.out), 1)
        self.native.build_leaves.assert_not_called()
        terminal = json.loads((self.out / "manifest.json").read_text())
        self.assertEqual(terminal["historical_interpretation"], "inconclusive")

    def test_leaves_are_fixed_same_profile_and_stop_preserves_parent_evidence(self):
        self.successful_geometry()
        self.native.build_leaves.side_effect = ValueError("synthetic leaf failure")
        self.assertEqual(subject.run(self.out), 1)
        args, kwargs = self.native.build_leaves.call_args
        self.assertEqual(args, (CLIP, ORACLE, PROFILE, INTERVALS))
        self.assertEqual(set(kwargs), {"emit"})
        self.assertTrue(callable(kwargs["emit"]))
        self.assertTrue((self.out / f"{CLIP}-census.json.gz").is_file())

    def test_bad_parent_count_owner_or_census_stops_before_classification(self):
        for defect in ("count", "null-owner", "object-owner", "census-error", "unstable-census"):
            with self.subTest(defect=defect):
                self.out = self.out.with_name(defect)
                self.native.owns_occurrence.return_value = True

                def mutate(g, p, _controls):
                    if defect in ("null-owner", "object-owner"):
                        self.native.owns_occurrence.return_value = None if defect == "null-owner" else Mock()
                    elif defect != "count":
                        endpoint = {"state": {"observation_stable": defect != "unstable-census"},
                                    "brep": b"synthetic failed census endpoint"}
                        if defect == "census-error":
                            endpoint["state"]["error"] = "synthetic native census error"
                            p[CLIP]["errors"] = ["synthetic native census error"]
                        p[CLIP].update(before=endpoint, after=deepcopy(endpoint))

                geometry = self.successful_geometry(mutate)
                archived = self.records[CLIP]["archived_state"]
                counts = dict(archived["shape_counts"])
                if defect == "count":
                    # Both readback states match, but their count disagrees with the unchanged census.
                    counts["TopAbs_FACE"] += 1
                    geometry["tickets"]["P"]["state"]["shape_counts"] = counts
                with (patch.dict(archived, {"shape_counts": counts}),
                      patch.object(subject, "classify_censuses", wraps=subject.classify_censuses) as classify):
                    self.assertEqual(subject.run(self.out), 1)
                    classify.assert_not_called()
                self.native.build_leaves.assert_not_called()
                terminal = self.terminal()
                self.assertEqual(terminal["historical_interpretation"], "inconclusive")
                self.assertFalse(terminal["continuity_qualified"])
                persisted = json.loads(gzip.decompress(
                    (self.out / f"{CLIP}-census.json.gz").read_bytes()))
                self.assertEqual(persisted["name"], CLIP)
                if "before" in persisted:
                    endpoint_raw = persisted["before"]["brep"]
                    self.assertEqual((self.out / endpoint_raw["path"]).read_bytes(),
                                     b"synthetic failed census endpoint")

    def test_late_leaf_and_control_failures_do_not_publish_historical_interpretation(self):
        for defect in ("leaf-after-emit", "missing-control"):
            with self.subTest(defect=defect):
                self.out = self.out.with_name(defect)
                geometry = self.successful_geometry()
                if defect == "leaf-after-emit":
                    def fail(_clip, _oracle, _profile, _intervals, *, emit):
                        emit(geometry["body_events"][0])
                        raise ValueError("synthetic late leaf failure")
                    self.native.build_leaves.side_effect = fail
                else:
                    self.native.build_face_controls.return_value.pop("negative_overlap")
                self.assertEqual(subject.run(self.out), 1)
                terminal = self.terminal()
                self.assertTrue(terminal["body_operations"])
                self.assertEqual(terminal["historical_interpretation"], "inconclusive")
                self.assertFalse(terminal["continuity_qualified"])

    def test_existing_destination_is_create_only_before_verification(self):
        self.out.mkdir()
        prior = self.out / "prior"
        prior.write_bytes(b"untouched")
        with self.assertRaises(FileExistsError):
            subject.run(self.out)
        self.inputs.assert_not_called()
        self.assertEqual(prior.read_bytes(), b"untouched")


class NativeImportContract(unittest.TestCase):
    def test_helper_resolution_rejects_wrong_namespace_or_spec_before_execution(self):
        expected = subject.ROOT / "experiments"
        helper = expected / (subject.MODULE.rsplit(".", 1)[-1] + ".py")
        for defect in ("namespace-path", "namespace-initializer", "helper-origin"):
            with self.subTest(defect=defect), TemporaryDirectory() as directory:
                foreign = Path(directory)
                namespace = ModuleSpec("experiments", loader=None, is_package=True)
                namespace.submodule_search_locations = [str(expected)]
                if defect == "namespace-path":
                    namespace.submodule_search_locations.append(str(foreign))
                if defect == "namespace-initializer":
                    namespace.origin = str(foreign / "__init__.py")
                spec = ModuleSpec(subject.MODULE, loader=Mock(),
                                  origin=str(foreign / helper.name if defect == "helper-origin" else helper))
                with (patch.object(subject, "find_spec", side_effect={
                    "experiments": namespace, subject.MODULE: spec,
                }.__getitem__, create=True), patch.object(subject, "import_module") as execute):
                    with self.assertRaises(ValueError):
                        subject.load_native()
                    execute.assert_not_called()
                    spec.loader.exec_module.assert_not_called()


class RetentionContract(unittest.TestCase):
    def test_physical_reserve_and_lossless_reuse_keep_existing_evidence_on_cap_failure(self):
        out = Path(self.enterContext(TemporaryDirectory()))
        store = subject.EvidenceStore(out, stored_limit=512, terminal_reserve=192)
        receipt = store.retain_bytes("first.brep", b"a" * 256)
        self.assertEqual(store.retain_bytes("first.brep", b"a" * 256), receipt)
        with self.assertRaises(ValueError):
            store.retain_bytes("second.brep", b"b" * 65)
        self.assertFalse((out / "second.brep").exists())
        self.assertEqual((out / "first.brep").read_bytes(), b"a" * 256)
        store.finish({"status": "failed", "eligible_final_verdict": False})
        self.assertLessEqual(sum(f.stat().st_size for f in out.iterdir()), 512)

    def test_compressible_report_cannot_bypass_expanded_case_limit(self):
        out = Path(self.enterContext(TemporaryDirectory()))
        store = subject.EvidenceStore(out, stored_limit=4096, terminal_reserve=256,
                                      expanded_case_limit=128, expanded_total_limit=512)
        store.retain_bytes("prior.brep", b"authentic synthetic bytes")
        with self.assertRaises(ValueError):
            store.retain_report("case.json.gz", {"payload": "a" * 256}, case="fixture")
        self.assertFalse((out / "case.json.gz").exists())
        store.finish({"status": "failed"})
        self.assertEqual((out / "prior.brep").read_bytes(), b"authentic synthetic bytes")

    def test_overlarge_manifest_cannot_leave_a_truncated_success(self):
        out = Path(self.enterContext(TemporaryDirectory()))
        store = subject.EvidenceStore(out, stored_limit=1024, terminal_reserve=192)
        store.retain_bytes("already.brep", b"fixture")
        store.finish({"status": "diagnostic-completed", "note": "x" * 600})
        terminal = json.loads((out / "manifest.json").read_text())
        self.assertEqual(terminal["status"], "failed")
        self.assertLessEqual((out / "manifest.json").stat().st_size, 192)
        self.assertEqual((out / "already.brep").read_bytes(), b"fixture")
