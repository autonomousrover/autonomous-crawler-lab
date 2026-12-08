"""Authenticated, narrow native sweep constructors for PV coupon071.

Importing this module is stdlib-only. Native loading requires the exact reviewed
closure/runtime. This module launches no jobs and supplies no fit verdict,
continuous-path acceptance, physical qualification or durable evidence collector.
"""
from copy import deepcopy
from fractions import Fraction
from importlib import metadata
from io import BytesIO
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re

_ROOT = Path(__file__).resolve().parents[1]
_EPS_MM3 = 1e-6
_CLOSURE_MAX = 16384
_INPUT_MAX = 1048576
_DIAGNOSTIC_MAX = 65536
_PRISM_COPY = True
_PRISM_CANONIZE = False
_EXPECTED = {'schema_version': 1,
 'stage_id': 'mechanical-pv-fork-mount-071',
 'legacy_producer': {'repository': 'https://github.com/pwdel/autonomous-crawler-lab',
                     'commit': 'ec3613b07d71b56f0af1f5e352ff44840919b4ca'},
 'legacy_sources': [{'path': 'experiments/mechanical_r2_cad.py',
                     'sha256': '4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d'},
                    {'path': 'experiments/mechanical_r2_boolean.py',
                     'sha256': 'ac6921e3e540862207f0e4df64b48b113e4db5aa8a57a12db8807be0fff0e62b'}],
 'runtime': {'python': '3.11.15',
             'system': 'Linux',
             'machine': 'x86_64',
             'packages': {'build123d': '0.13.0',
                          'cadquery-ocp-novtk': '8.0.1.1.0',
                          'cadquery-ocp-proxy': '8.0.1.1.0'},
             'lock': {'path': 'configs/mechanical-r2/cad-requirements-lock.txt',
                      'sha256': '94ac369b53ce8f61b9443a06126d0c2315431527a06f8b9b3b42ae78051b2e4b'},
             'threads': 1,
             'thread_env': {'OMP_NUM_THREADS': '1',
                            'OPENBLAS_NUM_THREADS': '1',
                            'MKL_NUM_THREADS': '1',
                            'NUMEXPR_NUM_THREADS': '1',
                            'VECLIB_MAXIMUM_THREADS': '1'}},
 'native_policy': {'healing': False, 'run_parallel': False, 'material_threshold_mm3': 1e-06}}


class NativeFailure(ValueError):
    """An essential native observation failed; no fallback result is available."""


def _q(value):
    if type(value) is int or isinstance(value, Fraction):
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction(str(value))
    raise ValueError("Expected a finite numeric input excluding bool")


def _vector(value):
    if type(value) not in (tuple, list) or len(value) != 3:
        raise ValueError("Expected a three-coordinate vector")
    return [_q(item) for item in value]


def segment(radius, height, origin, delta):
    """Validate only the reviewed stationary/positive-Z signed-Y segment family."""
    radius, height = _q(radius), _q(height)
    origin, delta = _vector(origin), _vector(delta)
    if radius <= 0 or height <= 0:
        raise ValueError("Cylinder radius and height must be positive")
    if delta[0] != 0 or delta[2] < 0 or (delta[2] == 0 and delta[1] != 0):
        raise ValueError("Only stationary or positive-Z signed-Y travel is supported")
    return dict(radius=radius, height=height, origin=origin, delta=delta)


def _spec(value):
    if type(value) is not dict or set(value) != {"radius", "height", "origin", "delta"}:
        raise ValueError("Unknown segment record")
    return segment(value["radius"], value["height"], value["origin"], value["delta"])


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def _closure_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate closure key")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("Nonfinite closure constant: " + value)

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)


def _input(relative, expected_sha):
    # Paths and hashes are fixed in this source, not supplied import selectors.
    path = _ROOT
    for item in Path(relative).parts:
        if item in ("", ".", "..") or Path(relative).is_absolute():
            raise ValueError("Closure input path is not repository-relative")
        path = path / item
        if path.is_symlink():
            raise ValueError("Closure input contains a symlink")
    if not path.is_file() or not 0 < path.stat().st_size <= _INPUT_MAX:
        raise ValueError("Closure input missing or oversized: " + relative)
    if not path.resolve().is_relative_to(_ROOT):
        raise ValueError("Closure input escapes repository")
    with path.open("rb") as stream:
        raw = stream.read(_INPUT_MAX + 1)
    if len(raw) > _INPUT_MAX:
        raise ValueError("Closure input grew beyond its byte limit")
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("Closure input SHA-256 changed: " + relative)
    return raw


def _lock():
    fixed = _EXPECTED["runtime"]["lock"]
    raw = _input(fixed["path"], fixed["sha256"])
    pins = {}
    for line in raw.decode("utf-8").splitlines():
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+!-]+)", line)
        if not match:
            raise ValueError("Closure lock has an unrecognized requirement")
        name = re.sub(r"[-_.]+", "-", match[1]).lower()
        if name in pins:
            raise ValueError("Closure lock has a duplicate package")
        pins[name] = match[2]
    if len(pins) != 58:
        raise ValueError("Closure lock package roster changed")
    return pins


def validate_closure(path):
    """Pure schema/fixed-content validation, without native imports or Git claims."""
    try:
        path = Path(path)
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= _CLOSURE_MAX:
            raise ValueError("Closure is missing, symlinked or oversized")
        with path.open("rb") as stream:
            raw = stream.read(_CLOSURE_MAX + 1)
        if len(raw) > _CLOSURE_MAX:
            raise ValueError("Closure grew beyond its byte limit")
        payload = _closure_json(raw)
        # Canonical bytes distinguish bool/int/float as well as unknown fields;
        # plain Python equality would incorrectly accept True in place of1.
        if _canonical(payload) != _canonical(_EXPECTED):
            raise ValueError("Closure schema, identity or fixed pins changed")
        for source in _EXPECTED["legacy_sources"]:
            _input(source["path"], source["sha256"])
        _lock()
        return deepcopy(payload)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise ValueError("Invalid closure: " + str(exc)) from exc


def load_native(path):
    """Authenticate all fixed inputs and actual runtime before lazy native import."""
    closure = validate_closure(path)
    runtime = closure["runtime"]
    if (platform.python_version() != runtime["python"] or
            platform.system() != runtime["system"] or platform.machine() != runtime["machine"]):
        raise NativeFailure("Native runtime does not match the reviewed closure")
    for name, version in _lock().items():
        try:
            actual = metadata.version(name)
        except metadata.PackageNotFoundError as exc:
            raise NativeFailure("Required native package missing: " + name) from exc
        if actual != version:
            raise NativeFailure("Native package version changed: " + name)
    for name, value in runtime["thread_env"].items():
        if os.environ.get(name) != value:
            raise NativeFailure("Native thread environment changed: " + name)
    # Legacy sources have been authenticated but are not imported by these
    # OCP-only constructors. No experiments namespace or alternate loader exists.
    return _Kernel(_bindings(), closure)


def _bindings():
    # This function is reachable only after load_native's complete input/runtime
    # gate. These exact-version APIs were inspected, not executed during authoring.
    from OCP.BRep import BRep_Tool
    from OCP.BOPAlgo import BOPAlgo_BOP, BOPAlgo_Operation
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace,
                                   BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire)
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
    from OCP.Bnd import Bnd_Box
    from OCP.GProp import GProp_GProps
    from OCP.TopoDS import TopoDS, TopoDS_Iterator
    from OCP.collections import List_TopoDS_Shape
    from OCP.gp import gp_Ax2, gp_Ax3, gp_Circ, gp_Cylinder, gp_Dir, gp_Pln, gp_Pnt, gp_Vec
    from build123d.persistence import serialize_shape
    return locals()


def _float(value):
    try:
        converted = float(value)
    except (ValueError, OverflowError) as exc:
        raise NativeFailure("Input has no finite native representation") from exc
    if not math.isfinite(converted):
        raise NativeFailure("Input has no finite native representation")
    return converted


class _Kernel:
    """Four reviewed constructors with in-memory observations, no run controller."""
    def __init__(self, bindings, closure):
        self._b = bindings
        self._closure = deepcopy(closure)
        self._observations = []  # Not a durable archive or a qualification result.

    def _walk(self, shape):
        yield shape
        iterator = self._b["TopoDS_Iterator"](shape, True, True)
        while iterator.More():
            yield from self._walk(iterator.Value())
            iterator.Next()

    def _topology(self, shape):
        result = []
        for node in self._walk(shape):
            transform = node.Location().Transformation()
            matrix = [[float(transform.Value(i, j)) for j in (1, 2, 3, 4)] for i in (1, 2, 3)]
            if not all(math.isfinite(value) for row in matrix for value in row):
                raise NativeFailure("Nonfinite native placement")
            row = {"type": node.ShapeType().name, "orientation": str(node.Orientation()),
                   "placement": matrix,
                   "flags": [bool(getattr(node, name)()) for name in
                             ("Free", "Modified", "Checked", "Orientable", "Closed", "Infinite", "Convex")]}
            if row["type"] in ("TopAbs_FACE", "TopAbs_EDGE", "TopAbs_VERTEX"):
                tolerance = float(node.TShape().Tolerance())
                if not math.isfinite(tolerance) or tolerance < 0:
                    raise NativeFailure("Invalid native entity tolerance")
                row["tolerance_mm_hex"] = tolerance.hex()
            result.append(row)
        return result

    def _snapshot(self, shape):
        if shape is None or shape.IsNull():
            raise NativeFailure("Missing or null native shape is never zero material")
        raw = self._b["serialize_shape"](shape)
        if type(raw) is not bytes or not raw:
            raise NativeFailure("Native serialization returned no BREP bytes")
        topology = self._topology(shape)
        if not self._b["BRepCheck_Analyzer"](shape).IsValid():
            raise NativeFailure("Invalid native shape")
        props = self._b["GProp_GProps"]()
        has_solids = any(row["type"] == "TopAbs_SOLID" for row in topology)
        has_faces = any(row["type"] == "TopAbs_FACE" for row in topology)
        if has_solids:
            self._b["BRepGProp"].VolumeProperties_s(shape, props)
            volume, area, measure_kind = float(props.Mass()), None, "volume"
        elif has_faces:
            self._b["BRepGProp"].SurfaceProperties_s(shape, props)
            volume, area, measure_kind = None, float(props.Mass()), "surface"
        else:
            raise NativeFailure("Unqualified empty or lower-dimensional native observation")
        measure = volume if has_solids else area
        box = self._b["Bnd_Box"]()
        self._b["BRepBndLib"].AddOptimal_s(shape, box, False, True)
        if box.IsVoid():
            raise NativeFailure("Native shape has undefined bounds")
        bounds = [list(box.CornerMin().Coord()), list(box.CornerMax().Coord())]
        centre = list(props.CentreOfMass().Coord())
        tensor = props.MatrixOfInertia()
        inertia = [[tensor.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]
        scalars = [measure, *centre, *(x for row in bounds for x in row),
                   *(x for row in inertia for x in row)]
        if measure < 0 or not all(math.isfinite(float(value)) for value in scalars):
            raise NativeFailure("Native properties are negative or nonfinite")
        if raw != self._b["serialize_shape"](shape) or topology != self._topology(shape):
            raise NativeFailure("Native observation changed its operand")
        return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                "topology": topology, "volume_mm3": volume, "area_mm2": area,
                "measure_kind": measure_kind, "bounds_mm": bounds, "com_mm": centre,
                "central_inertia": inertia,
                "central_inertia_units": "mm5" if has_solids else "mm4"}, raw

    def _solid(self, shape):
        state, raw = self._snapshot(shape)
        if (state["volume_mm3"] is None or state["volume_mm3"] <= _EPS_MM3 or
                sum(row["type"] == "TopAbs_SOLID" for row in state["topology"]) != 1):
            raise NativeFailure("Expected one valid positive solid")
        return shape

    def _face(self, builder):
        face = builder.Face()
        if not builder.IsDone() or face.IsNull() or face.ShapeType().name != "TopAbs_FACE":
            raise NativeFailure("Planar or curved face construction failed")
        if not self._b["BRepCheck_Analyzer"](face).IsValid():
            raise NativeFailure("Constructed face is invalid")
        props = self._b["GProp_GProps"]()
        self._b["BRepGProp"].SurfaceProperties_s(face, props)
        area = float(props.Mass())
        if not math.isfinite(area) or area <= 0:
            raise NativeFailure("Expected positive face area")
        return face

    def _axis(self, origin, down=False):
        x, y, z = map(_float, origin)
        return self._b["gp_Ax2"](self._b["gp_Pnt"](x, y, z),
                                  self._b["gp_Dir"](0, 0, -1 if down else 1),
                                  self._b["gp_Dir"](1, 0, 0))

    def _cylinder(self, spec):
        constructor = self._b["BRepPrimAPI_MakeCylinder"](
            self._axis(spec["origin"]), _float(spec["radius"]), _float(spec["height"]))
        shape = constructor.Shape()
        if not constructor.IsDone():
            raise NativeFailure("Cylinder construction did not complete")
        return self._solid(shape)

    def _disk(self, origin, radius):
        axis = self._axis(origin)
        edge_builder = self._b["BRepBuilderAPI_MakeEdge"](self._b["gp_Circ"](axis, _float(radius)))
        edge = edge_builder.Edge()
        if not edge_builder.IsDone():
            raise NativeFailure("Circle edge construction did not complete")
        wire_builder = self._b["BRepBuilderAPI_MakeWire"](edge)
        wire = wire_builder.Wire()
        if not wire_builder.IsDone():
            raise NativeFailure("Disk wire construction did not complete")
        plane = self._b["gp_Pln"](self._b["gp_Ax3"](
            self._b["gp_Pnt"](*(map(_float, origin))), self._b["gp_Dir"](0, 0, 1),
            self._b["gp_Dir"](1, 0, 0)))
        return self._face(self._b["BRepBuilderAPI_MakeFace"](plane, wire, True))

    def _prism(self, face, delta):
        if face.ShapeType().name != "TopAbs_FACE":
            raise NativeFailure("A prism basis must be a face, never a3Dsolid")
        before, raw = self._snapshot(face)
        record = {"kind": "face-prism", "copy": _PRISM_COPY, "canonize": _PRISM_CANONIZE,
                  "delta_exact": [str(value) for value in delta], "before": before,
                  "input_brep": raw}
        self._observations.append(record)
        try:
            constructor = self._b["BRepPrimAPI_MakePrism"](
                face, self._b["gp_Vec"](*(map(_float, delta))), _PRISM_COPY, _PRISM_CANONIZE)
            shape = constructor.Shape()
            if not constructor.IsDone():
                raise NativeFailure("Face prism construction did not complete")
            self._solid(shape)
            after, after_raw = self._snapshot(face)
            record["after"] = after
            if after != before or after_raw != raw:
                raise NativeFailure("Face prism changed its source face")
            record["result"], record["result_brep"] = self._snapshot(shape)
            return shape
        except Exception as exc:
            record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def _bop(self, kind, arguments, tools):
        if not arguments or not tools or kind not in ("COMMON", "CUT", "FUSE"):
            raise NativeFailure("Invalid whole Boolean operation roster")
        operands = list(arguments) + list(tools)
        before = [self._snapshot(shape) for shape in operands]
        operation = self._b["BOPAlgo_BOP"]()
        args, tool_list = self._b["List_TopoDS_Shape"](), self._b["List_TopoDS_Shape"]()
        for shape in arguments:
            args.Append(shape)
        for shape in tools:
            tool_list.Append(shape)
        selected = getattr(self._b["BOPAlgo_Operation"], "BOPAlgo_" + kind)
        operation.SetArguments(args)
        operation.SetTools(tool_list)
        operation.SetOperation(selected)
        operation.SetNonDestructive(True)
        operation.SetRunParallel(False)
        if operation.NonDestructive() is not True or operation.RunParallel() is not False or operation.Operation() != selected:
            raise NativeFailure("Whole Boolean configuration was not retained")
        record = {"kind": kind, "algorithm": "BOPAlgo_BOP", "before": before,
                  "diagnostics_available": False}
        self._observations.append(record)
        try:
            returned = operation.Perform()  # No IsDone exists in this hierarchy.
            record["perform_return_is_none"] = returned is None
            errors, warnings = operation.HasErrors(), operation.HasWarnings()
            record.update(has_errors=errors, has_warnings=warnings)
            report = operation.GetReport()
            record["report_type"] = type(report).__module__ + "." + type(report).__name__
            error_stream, warning_stream = BytesIO(), BytesIO()
            error_return = operation.DumpErrors(error_stream)
            record["raw_errors"] = error_stream.getvalue()
            warning_return = operation.DumpWarnings(warning_stream)
            record["raw_warnings"] = warning_stream.getvalue()
            if (returned is not None or type(errors) is not bool or type(warnings) is not bool or
                    report is None or type(report).__name__ != "Message_Report" or
                    error_return is not None or warning_return is not None):
                raise NativeFailure("Whole Boolean completion or report contract unavailable")
            if any(len(record[key]) > _DIAGNOSTIC_MAX for key in ("raw_errors", "raw_warnings")):
                raise NativeFailure("Whole Boolean diagnostic capture exceeded limit")
            record["diagnostics_available"] = True
            if errors or warnings:
                raise NativeFailure("Whole Boolean reported errors or warnings: " + json.dumps({
                    "kind": kind, "has_errors": errors, "has_warnings": warnings,
                    "report_type": record["report_type"],
                    "raw_errors_b64": base64.b64encode(record["raw_errors"]).decode("ascii"),
                    "raw_warnings_b64": base64.b64encode(record["raw_warnings"]).decode("ascii"),
                }, sort_keys=True, separators=(",", ":")))
            result = operation.Shape()
            record["result"], record["result_brep"] = self._snapshot(result)
            after = [self._snapshot(shape) for shape in operands]
            record["after"] = after
            if after != before:
                raise NativeFailure("Whole Boolean changed an operand")
            return result
        except Exception as exc:
            record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def _fuse(self, pieces):
        operands = list(pieces.values())
        return self._solid(self._bop("FUSE", operands[:1], operands[1:]))

    def _rectangle(self, spec):
        x, y, z = spec["origin"]
        radius, height = spec["radius"], spec["height"]
        dy, dz = spec["delta"][1:]
        vertices = [(y, z), (y, z + height), (y + dy, z + height + dz), (y + dy, z + dz)]
        if dy > 0:
            vertices = [vertices[0], vertices[3], vertices[2], vertices[1]]
        # The declared YZ loop has positive signed area in +Y/+Z coordinates,
        # hence normal+X, for both signs of dy. No postconstruction reversal.
        return self._yz_prism(spec, vertices, 4, "swept-rectangle")

    def _yz_prism(self, spec, vertices, expected_corner_count, role):
        x, y, z = spec["origin"]
        radius = spec["radius"]
        n = expected_corner_count
        if (type(n) is not int or n not in (3, 4) or
                role not in ("swept-rectangle", "driver-web") or
                type(vertices) not in (list, tuple) or len(vertices) != n or
                any(type(v) not in (list, tuple) or len(v) != 2 for v in vertices)):
            raise NativeFailure("YZ prism requires its declared three or four corners")
        vertices = [tuple(_q(value) for value in vertex) for vertex in vertices]
        if len(set(vertices)) != n:
            raise NativeFailure("YZ polygon lost a distinct exact corner")
        area2 = sum(vertices[i][0] * vertices[(i + 1) % n][1] -
                    vertices[(i + 1) % n][0] * vertices[i][1] for i in range(n))
        if area2 <= 0:
            raise NativeFailure("YZ polygon exact winding is not positive X")
        expected = [(_float(x - radius), _float(yy), _float(zz)) for yy, zz in vertices]
        if len(set(expected)) != n:
            raise NativeFailure("YZ polygon native coordinates lost a distinct corner")
        native_area2 = sum(Fraction(expected[i][1]) * Fraction(expected[(i + 1) % n][2]) -
                           Fraction(expected[(i + 1) % n][1]) * Fraction(expected[i][2])
                           for i in range(n))
        if native_area2 <= 0:
            raise NativeFailure("YZ polygon native winding is not positive X")
        record = {"kind": "YZ-polygon", "role": role, "expected_corner_count": n,
                  "signed_area_exact": str(area2 / 2),
                  "expected_native_corners": expected, "steps": []}
        self._observations.append(record)

        def point(vertex):
            if vertex.IsNull() or vertex.ShapeType().name != "TopAbs_VERTEX":
                raise NativeFailure("YZ polygon has a missing native vertex")
            native = self._b["BRep_Tool"].Pnt_s(self._b["TopoDS"].Vertex(vertex))
            coords = tuple(float(value) for value in native.Coord())
            if not all(math.isfinite(value) for value in coords):
                raise NativeFailure("YZ polygon has a nonfinite native corner")
            return coords

        def edge_proof(edge, endpoints):
            if edge.IsNull() or edge.ShapeType().name != "TopAbs_EDGE":
                raise NativeFailure("YZ polygon has a missing native edge")
            if not self._b["BRepCheck_Analyzer"](edge).IsValid():
                raise NativeFailure("YZ polygon has an invalid native edge")
            unique = []
            for child in self._walk(edge):
                if child.ShapeType().name == "TopAbs_VERTEX" and not any(child.IsSame(v) for v in unique):
                    unique.append(child)
            coords = [point(vertex) for vertex in unique]
            if len(unique) != 2 or set(coords) != set(endpoints):
                raise NativeFailure("YZ polygon edge does not join its declared corners")
            return coords, unique

        polygon = self._b["BRepBuilderAPI_MakePolygon"]()
        try:
            # The first Add seeds a vertex: no last edge or valid wire exists yet.
            polygon.Add(self._b["gp_Pnt"](*expected[0]))
            seeded = point(polygon.FirstVertex())
            seed_added, seed_done = polygon.Added(), polygon.IsDone()
            record["steps"].append({"ordinal": 0, "kind": "seed", "corner": seeded,
                                    "added_edge": seed_added, "wire_done": seed_done})
            if seeded != expected[0] or seed_added is not False or seed_done is not False:
                raise NativeFailure("YZ polygon did not seed exactly its first corner")
            for ordinal in range(1, n):
                polygon.Add(self._b["gp_Pnt"](*expected[ordinal]))
                added, done = polygon.Added(), polygon.IsDone()
                if added is not True or done is not True:
                    raise NativeFailure("YZ polygon omitted a subsequent declared edge")
                corner = point(polygon.LastVertex())  # Only before Close.
                coords, _ = edge_proof(polygon.Edge(), (expected[ordinal - 1], expected[ordinal]))
                record["steps"].append({"ordinal": ordinal, "kind": "edge", "corner": corner,
                                        "added_edge": added, "edge_corners": coords})
                if corner != expected[ordinal]:
                    raise NativeFailure("YZ polygon changed a declared corner")
            polygon.Close()
            closing_added, done = polygon.Added(), polygon.IsDone()
            if closing_added is not True or done is not True:
                raise NativeFailure("YZ polygon omitted its closing edge")
            closing, _ = edge_proof(polygon.Edge(), (expected[n - 1], expected[0]))
            record["steps"].append({"ordinal": n, "kind": "closing-edge", "added_edge": closing_added,
                                    "edge_corners": closing})
            # Close does not have to replace the builder's LastVertex with its
            # FirstVertex. Read the actual closing edge and wire instead.
            wire = polygon.Wire()
            if (wire.IsNull() or wire.ShapeType().name != "TopAbs_WIRE" or wire.Closed() is not True or
                    not self._b["BRepCheck_Analyzer"](wire).IsValid()):
                raise NativeFailure("YZ polygon did not produce a valid closed wire")
            edges = [child for child in self._walk(wire) if child.ShapeType().name == "TopAbs_EDGE"]
            unique_edges, unique_vertices, pairs = [], [], []
            indices = {coords: index for index, coords in enumerate(expected)}
            for edge in edges:
                if any(edge.IsSame(previous) for previous in unique_edges):
                    raise NativeFailure("YZ polygon repeats an edge")
                unique_edges.append(edge)
                native_vertices = []
                for child in self._walk(edge):
                    if child.ShapeType().name == "TopAbs_VERTEX" and not any(child.IsSame(v) for v in native_vertices):
                        native_vertices.append(child)
                coords = [point(vertex) for vertex in native_vertices]
                if len(coords) != 2 or any(corner not in indices for corner in coords):
                    raise NativeFailure("YZ wire contains an unexpected edge or corner")
                pair = frozenset(indices[corner] for corner in coords)
                if len(pair) != 2:
                    raise NativeFailure("YZ wire has a self-loop edge")
                pairs.append(pair)
                for vertex in native_vertices:
                    if not any(vertex.IsSame(previous) for previous in unique_vertices):
                        unique_vertices.append(vertex)
            expected_pairs = {frozenset((index, (index + 1) % n)) for index in range(n)}
            if len(unique_edges) != n or len(unique_vertices) != n or set(pairs) != expected_pairs:
                raise NativeFailure("YZ wire does not contain exactly the declared edges and corners")
            adjacent = {index: set() for index in range(n)}
            for pair in pairs:
                first, second = tuple(pair)
                adjacent[first].add(second)
                adjacent[second].add(first)
            reached, pending = set(), [0]
            while pending:
                index = pending.pop()
                if index not in reached:
                    reached.add(index)
                    pending.extend(adjacent[index] - reached)
            if len(reached) != n or any(len(neighbors) != 2 for neighbors in adjacent.values()):
                raise NativeFailure("YZ wire is not one connected declared-corner cycle")
            raw = self._b["serialize_shape"](wire)
            if type(raw) is not bytes or not raw:
                raise NativeFailure("YZ wire has no native BREP readout")
            record.update(closed=True, edge_count=n, native_vertex_count=n, connected=True,
                          edge_pairs=[sorted(pair) for pair in pairs],
                          native_corners=[point(vertex) for vertex in unique_vertices],
                          wire_brep=raw, wire_sha256=hashlib.sha256(raw).hexdigest(),
                          wire_topology=self._topology(wire))
        except Exception as exc:
            record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
        plane = self._b["gp_Pln"](self._b["gp_Ax3"](
            self._b["gp_Pnt"](_float(x - radius), _float(y), _float(z)),
            self._b["gp_Dir"](1, 0, 0), self._b["gp_Dir"](0, 1, 0)))
        face = self._face(self._b["BRepBuilderAPI_MakeFace"](plane, wire, True))
        return self._prism(face, (2 * radius, Fraction(0), Fraction(0)))

    def five_piece(self, spec):
        spec = _spec(spec)
        dy, dz = spec["delta"][1:]
        if dy == 0:
            label = "stationary" if dz == 0 else "axial"
            axial = deepcopy(spec)
            axial["height"] += dz
            shape = self._cylinder(axial)
            return {"shape": shape, "pieces": {"source" if dz == 0 else "axial": shape},
                    "construction": label}
        x, y, z = spec["origin"]
        end = deepcopy(spec)
        end["origin"] = [a + b for a, b in zip(spec["origin"], spec["delta"])]
        pieces = {"start": self._cylinder(spec), "end": self._cylinder(end),
                  "bottom_prism": self._prism(self._disk(spec["origin"], spec["radius"]), spec["delta"]),
                  "top_prism": self._prism(self._disk((x, y, z + spec["height"]), spec["radius"]), spec["delta"]),
                  "rectangle_prism": self._rectangle(spec)}
        return {"shape": self._fuse(pieces), "pieces": pieces, "construction": "five-piece"}

    def boundary_reference(self, spec):
        spec = _spec(spec)
        dy, dz = spec["delta"][1:]
        if dy == 0:
            # Independent known cylinder, never a call/fallback to five_piece.
            reference = deepcopy(spec)
            reference["height"] += dz
            shape = self._cylinder(reference)
            return {"shape": shape, "pieces": {"source" if dz == 0 else "axial": shape},
                    "construction": "stationary" if dz == 0 else "axial"}
        x, y, z = spec["origin"]
        surface_axes = self._b["gp_Ax3"](self._b["gp_Pnt"](_float(x), _float(y), _float(z)),
                        self._b["gp_Dir"](0, 0, 1), self._b["gp_Dir"](1, 0, 0))
        cylinder_surface = self._b["gp_Cylinder"](surface_axes, _float(spec["radius"]))
        u0, u1 = (0.0, math.pi) if dy > 0 else (math.pi, 2 * math.pi)
        curved = self._face(self._b["BRepBuilderAPI_MakeFace"](
            cylinder_surface, u0, u1, 0.0, _float(spec["height"])))
        pieces = {"start": self._cylinder(spec),
                  "top_prism": self._prism(self._disk((x, y, z + spec["height"]), spec["radius"]), spec["delta"]),
                  "curved_prism": self._prism(curved, spec["delta"])}
        return {"shape": self._fuse(pieces), "pieces": pieces, "construction": "boundary-face"}

    def _driver_clip_metadata(self, spec):
        x, y, z = spec["origin"]
        radius = spec["radius"]
        dy = spec["delta"][1]
        record = {"kind": "driver-clip-metadata", "top_plane_exact": "250",
                  "purpose": "enclosure metadata only; not a primary COMMON operand",
                  "primary_common_executed": False}
        self._observations.append(record)
        try:
            clip_origin = (x - radius - 1, max(y, y + dy) + radius + 1, Fraction(250))
            clip_builder = self._b["BRepPrimAPI_MakeBox"](
                self._axis(clip_origin, down=True), _float(2 * radius + 2),
                _float(abs(dy) + 2 * radius + 2), _float(250 - z + 1))
            clip_box = clip_builder.Shape()
            if not clip_builder.IsDone():
                raise NativeFailure("Driver clipping box did not complete")
            self._solid(clip_box)
            corners = {tuple(float(value) for value in self._b["BRep_Tool"].Pnt_s(
                self._b["TopoDS"].Vertex(node)).Coord()) for node in self._walk(clip_box)
                if node.ShapeType().name == "TopAbs_VERTEX"}
            if (len(corners) != 8 or not all(math.isfinite(value) for corner in corners for value in corner) or
                    max(corner[2] for corner in corners) != 250):
                raise NativeFailure("Driver clip metadata lacks its actual native top250 plane")
            record["native_corners"] = sorted(corners)
            record["state"], record["brep"] = self._snapshot(clip_box)
            record["complete"] = True
            return clip_box
        except Exception as exc:
            record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def _driver_direct(self, spec):
        spec = _spec(spec)
        x, y, z = spec["origin"]
        radius, height = spec["radius"], spec["height"]
        dy, dz = spec["delta"][1:]
        if z + height != 250 or dz > height:
            raise ValueError("Driver requires exact initial top250 and travel no farther than zero height")
        if dy == 0:
            raise ValueError("Direct driver requires nonzero signed-Y travel")
        remaining = height - dz
        record = {"kind": "driver-construction", "construction_id": "direct-shrinking-union-v1",
                  "role": "primary", "primary_common_executed": False, "complete": False,
                  "spec_exact": {"radius": str(radius), "height": str(height),
                                 "origin": [str(value) for value in spec["origin"]],
                                 "delta": [str(value) for value in spec["delta"]]},
                  "top_plane_exact": "250", "closed_endpoint_policy": "closed sweep including final disk",
                  "branch": "q=H" if remaining == 0 else "q<H",
                  "omitted_pieces": {"end": "exact zero remaining height; bottom-prism cap supplies final disk"}
                                    if remaining == 0 else {},
                  "observation_start": len(self._observations)}
        self._observations.append(record)

        def capture(shape):
            state, raw = self._snapshot(shape)
            return {"state": state, "brep": raw}

        def witness_capture(bundle):
            return {"shape": capture(bundle["shape"]),
                    "pieces": {name: capture(shape) for name, shape in bundle["pieces"].items()}}

        try:
            begin = len(self._observations)
            unclipped = self.five_piece(spec)
            witness_before = witness_capture(unclipped)
            record["unclipped_witness"] = {
                "construction": unclipped["construction"], "purpose": "genuine constant-height swept witness only",
                "observation_range": [begin, len(self._observations)], "before": witness_before}
            begin = len(self._observations)
            clip_box = self._driver_clip_metadata(spec)
            clip_before = capture(clip_box)
            record["clip_box"] = {"purpose": "actual top250 enclosure metadata; no primary COMMON",
                                  "observation_range": [begin, len(self._observations)], "before": clip_before}
            end_tool = None
            end_begin = len(self._observations)
            if remaining > 0:
                end = deepcopy(spec)
                end["height"] = remaining
                end["origin"] = [a + b for a, b in zip(spec["origin"], spec["delta"])]
                end_tool = self._cylinder(end)
                record["end_tool_before"] = capture(end_tool)
            else:
                record["end_tool_before"] = None
            record["end_tool_observation_range"] = [end_begin, len(self._observations)]
            pieces, piece_ranges, before = {}, {}, {}
            record["piece_observation_ranges"] = piece_ranges
            record["positive_pieces_before"] = before
            begin = len(self._observations)
            pieces["initial"] = self._cylinder(spec)
            piece_ranges["initial"] = [begin, len(self._observations)]
            before["initial"] = capture(pieces["initial"])
            if end_tool is not None:
                pieces["end"] = end_tool
                piece_ranges["end"] = record["end_tool_observation_range"]
                before["end"] = record["end_tool_before"]
            begin = len(self._observations)
            pieces["bottom_prism"] = self._prism(self._disk(spec["origin"], radius), spec["delta"])
            piece_ranges["bottom_prism"] = [begin, len(self._observations)]
            before["bottom_prism"] = capture(pieces["bottom_prism"])
            vertices = [(y, z), (y, Fraction(250)), (y + dy, Fraction(250)), (y + dy, z + dz)]
            n = 4
            if remaining == 0:
                if vertices[2] != vertices[3]:
                    raise NativeFailure("Full-travel driver web lost its exact duplicate endpoint")
                vertices = vertices[:3]  # Remove only the prescribed p3=p2 duplicate.
                n = 3
            if dy > 0:
                vertices = [vertices[0], *vertices[:0:-1]]
            begin = len(self._observations)
            pieces["web"] = self._yz_prism(spec, vertices, n, "driver-web")
            piece_ranges["web"] = [begin, len(self._observations)]
            before["web"] = capture(pieces["web"])
            record["web_corner_count"] = n
            record["end_piece_reuses_returned_end_tool"] = end_tool is not None
            record["fuse_operand_order"] = list(pieces)
            begin = len(self._observations)
            result = self._fuse(pieces)
            record["direct_fuse_observation_range"] = [begin, len(self._observations)]
            record["direct_result"] = capture(result)
            after = {name: capture(shape) for name, shape in pieces.items()}
            record["positive_pieces_after"] = after
            witness_after = witness_capture(unclipped)
            record["unclipped_witness"]["after"] = witness_after
            clip_after = capture(clip_box)
            record["clip_box"]["after"] = clip_after
            end_after = capture(end_tool) if end_tool is not None else None
            record["end_tool_after"] = end_after
            if (before != after or witness_before != witness_after or clip_before != clip_after or
                    record["end_tool_before"] != end_after):
                raise NativeFailure("Direct driver changed a piece or returned witness operand")
            record["operand_states_unchanged"] = True
            record["observation_end"] = len(self._observations)
            record["complete"] = True
            return {"shape": result, "unclipped": unclipped, "clip_box": clip_box,
                    "end_tool": end_tool, "zero_height_end": remaining == 0}
        except Exception as exc:
            record["observation_end"] = len(self._observations)
            record["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def _driver(self, spec, builder):
        spec = _spec(spec)
        x, y, z = spec["origin"]
        radius, height = spec["radius"], spec["height"]
        dy, dz = spec["delta"][1:]
        if z + height != 250 or dz > height:
            raise ValueError("Driver requires exact initial top250 and travel no farther than zero height")
        unclipped = builder(spec)
        # Anchor the clipping box on z250, directed downwards. Its base plane is
        # the exact native z250 input, not a rounded bottom+height sum. LocalY is
        # -Y for this axis, so place the origin at the conservative highY bound.
        clip_origin = (x - radius - 1, max(y, y + dy) + radius + 1, Fraction(250))
        clip_builder = self._b["BRepPrimAPI_MakeBox"](
            self._axis(clip_origin, down=True), _float(2 * radius + 2),
            _float(abs(dy) + 2 * radius + 2), _float(250 - z + 1))
        clip_box = clip_builder.Shape()
        if not clip_builder.IsDone():
            raise NativeFailure("Driver clipping box did not complete")
        self._solid(clip_box)
        clipped = self._solid(self._bop("COMMON", [unclipped["shape"]], [clip_box]))
        remaining = height - dz
        end_tool = None
        if remaining > 0:
            end = deepcopy(spec)
            end["height"] = remaining
            end["origin"] = [a + b for a, b in zip(spec["origin"], spec["delta"])]
            end_tool = self._cylinder(end)
        return {"shape": clipped, "unclipped": unclipped, "clip_box": clip_box,
                "end_tool": end_tool, "zero_height_end": remaining == 0}

    def driver_sweep(self, spec):
        spec = _spec(spec)
        if spec["delta"][1] == 0:
            return self._driver(spec, self.five_piece)
        return self._driver_direct(spec)

    def driver_reference(self, spec):
        return self._driver(spec, self.boundary_reference)


# Append-only pure observer forecast fragment; no native or filesystem access.
# Reuses the frozen prefix globals: _canonical, _q, hashlib, math, re.
_obs_forecast_stage = "mechanical-pv-fork-mount-071"
_obs_forecast_anchor = "6a734ad39a4118c799b2bcf0a7c9aa6ab534c2aeada9fcefffef0e00c77a836c"
_obs_forecast_scope_pin = "0da5bcebd1ab790273b3e9a387f4fa0d84491ea7d2b351ab76cb38249c585dc0"
_obs_forecast_scope_path = "configs/mechanical-r2/pv071-observer-qualification-scope.json"
_obs_forecast_defaults = {"science_bytes": 8388608, "gzip_bytes": 4194304,
                          "detail_expanded_bytes": 65536, "case_shards": 8,
                          "total_shards": 48, "case_expanded_bytes": 33554432,
                          "aggregate_expanded_bytes": 100663296}
_obs_forecast_ref_fields = {"kind", "path", "sha256", "compressed_bytes", "expanded_sha256", "expanded_bytes"}
_obs_forecast_receipt_fields = {"state", "case_id", "shard_id", "op_id", "committed_bytes", "prefix_sha256", "frame_seq"}
_obs_forecast_audit_fields = {"storage_valid", "native_qualified", "whole_hardware_qualified", "whole_vehicle_qualified",
    "shards", "current", "detail_shards", "per_case_shards", "physical_bytes", "science_bytes", "terminal_physical_bytes",
    "peak_physical_bytes", "peak_science_bytes", "blob_count", "unique_compressed_bytes", "aggregate_unique_expanded_bytes",
    "per_case_unique_expanded_bytes", "logical_reference_count", "logical_expanded_bytes", "committed_prefix_valid", "tail",
    "unindexed_files", "incomplete", "auto_resume"}


def _obs_forecast_fields(value, fields, label):
    if type(value) is not dict or set(value) != set(fields):
        raise ValueError("Observer forecast " + label + " fields changed")


def _obs_forecast_int(value, label, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError("Observer forecast invalid " + label)
    return value


def _obs_forecast_name(value, label="ID"):
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value) is None:
        raise ValueError("Observer forecast invalid " + label)
    return value


def _obs_forecast_sha(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Observer forecast invalid SHA256")
    return value


def _obs_forecast_case(value):
    if type(value) is not str or re.fullmatch(r"C0[0-9]", value) is None:
        raise ValueError("Observer forecast invalid case")
    return value


def _obs_forecast_path(value):
    if (type(value) is not str or not value or len(value) > 512 or value.startswith("/") or
            "\\" in value or any(p in ("", ".", "..") for p in value.split("/"))):
        raise ValueError("Observer forecast invalid relative path")
    return value


def _obs_forecast_bytes(value, maximum, label):
    # Detect cycles/non-JSON values before the existing canonical encoder.
    active, stack = set(), [(value, False)]
    while stack:
        item, leaving = stack.pop()
        if type(item) in (dict, list):
            identity = id(item)
            if leaving:
                active.remove(identity)
            else:
                if identity in active:
                    raise ValueError("Observer forecast cyclic " + label)
                if type(item) is dict and any(type(k) is not str for k in item):
                    raise ValueError("Observer forecast nonstring JSON key")
                active.add(identity)
                stack.append((item, True))
                stack.extend((x, False) for x in (item.values() if type(item) is dict else item))
        elif item is not None and type(item) not in (str, int, float, bool):
            raise ValueError("Observer forecast non-JSON " + label)
        elif type(item) is float and not math.isfinite(item):
            raise ValueError("Observer forecast nonfinite " + label)
    try:
        raw = _canonical(value)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError("Observer forecast invalid " + label) from exc
    if len(raw) > maximum:
        raise ValueError("Observer forecast oversized " + label)
    return raw


def _obs_forecast_pin(value):
    _obs_forecast_fields(value, {"path", "bytes", "sha256"}, "file pin")
    _obs_forecast_path(value["path"])
    _obs_forecast_int(value["bytes"], "file bytes", 1)
    _obs_forecast_sha(value["sha256"])


def _obs_forecast_rational(value):
    if type(value) is not str or len(value) > 64 or re.fullmatch(r"-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?", value) is None:
        raise ValueError("Observer forecast noncanonical rational")
    bits = value.split("/")
    result = _q(int(bits[0])) / _q(int(bits[1]) if len(bits) == 2 else 1)
    if str(result) != value:
        raise ValueError("Observer forecast noncanonical rational")
    return result


def _obs_forecast_ids(values, label, maximum=None):
    if type(values) is not list or (maximum is not None and len(values) > maximum):
        raise ValueError("Observer forecast invalid " + label)
    for value in values:
        _obs_forecast_name(value, label)
    if len(values) != len(set(values)):
        raise ValueError("Observer forecast repeated " + label)
    return values


def _obs_forecast_scope(scope):
    raw = _obs_forecast_bytes(scope, 65536, "scope")
    _obs_forecast_fields(scope, {"schema_version", "record_kind", "stage_id", "scope_kind", "mode", "evidence_role",
        "target_case_credit", "case_id", "case_plan_sha256", "case_plan_absence_reason", "project_source_sha256",
        "source_inputs", "fixture_recipe", "profile", "frames", "recipes", "operands", "queries", "proof_specs",
        "groups", "padding"}, "scope")
    fixed = {"schema_version": 1, "record_kind": "pv071-observer-scope", "stage_id": _obs_forecast_stage,
             "scope_kind": "observer-qualification-v1", "mode": "qualification", "evidence_role": "observer-qualification",
             "target_case_credit": False, "case_id": "C03", "case_plan_sha256": None,
             "case_plan_absence_reason": "qualification-only", "profile": "observer-box-qualification-v1"}
    for key, expected in fixed.items():
        if type(scope[key]) is not type(expected) or scope[key] != expected:
            raise ValueError("Observer forecast unsupported scope " + key)
    _obs_forecast_sha(scope["project_source_sha256"])
    _obs_forecast_fields(scope["source_inputs"], {"protocol", "closure", "evidence_store"}, "source inputs")
    for pin in [*scope["source_inputs"].values(), scope["fixture_recipe"]]:
        _obs_forecast_pin(pin)
    for table in ("frames", "recipes", "operands", "queries", "proof_specs", "groups", "padding"):
        if type(scope[table]) is not dict or not scope[table]:
            raise ValueError("Observer forecast empty/invalid scope table " + table)
        for key in scope[table]:
            _obs_forecast_name(key, table + " key")
    for key, frame in scope["frames"].items():
        _obs_forecast_fields(frame, {"frame_id", "world_transform", "arm", "phase", "direction", "live_membership"}, "frame")
        if frame["frame_id"] != key or frame["arm"] is not None or frame["direction"] not in ("ordered", "forward", "reverse"):
            raise ValueError("Observer forecast invalid frame binding")
        _obs_forecast_name(frame["phase"])
        _obs_forecast_ids(frame["live_membership"], "live membership")
        matrix = frame["world_transform"]
        if type(matrix) is not list or len(matrix) != 3 or any(type(row) is not list or len(row) != 4 for row in matrix):
            raise ValueError("Observer forecast invalid rigid frame")
        m = [[_obs_forecast_rational(x) for x in row] for row in matrix]
        if any(sum(m[k][i] * m[k][j] for k in range(3)) != (1 if i == j else 0) for i in range(3) for j in range(3)):
            raise ValueError("Observer forecast nonrigid frame")
        determinant = sum(m[0][i] * (m[1][(i+1)%3] * m[2][(i+2)%3] - m[1][(i+2)%3] * m[2][(i+1)%3]) for i in range(3))
        if determinant != 1:
            raise ValueError("Observer forecast reflected frame")
    for key, recipe in scope["recipes"].items():
        _obs_forecast_fields(recipe, {"recipe_id", "kind", "low_mm", "high_mm", "frame_id"}, "box recipe")
        _obs_forecast_name(recipe["frame_id"])
        if recipe["recipe_id"] != key or recipe["kind"] != "axis_aligned_box_v1" or recipe["frame_id"] not in scope["frames"]:
            raise ValueError("Observer forecast invalid box recipe")
        for vector in (recipe["low_mm"], recipe["high_mm"]):
            if type(vector) is not list or len(vector) != 3:
                raise ValueError("Observer forecast invalid box vector")
        lo = [_obs_forecast_rational(x) for x in recipe["low_mm"]]
        hi = [_obs_forecast_rational(x) for x in recipe["high_mm"]]
        if any(a >= b for a, b in zip(lo, hi)):
            raise ValueError("Observer forecast nonpositive box")
    for key, operand in scope["operands"].items():
        _obs_forecast_fields(operand, {"operand_id", "physical_owner_ids", "role", "source_identity", "occurrence_id",
            "expected_multiplicity", "recipe_id", "frame_id", "phase", "direction", "live_membership", "source_record_ref",
            "registration", "parent_query_id", "original_operand_id", "required_material", "target_case_credit"}, "operand")
        _obs_forecast_name(operand["frame_id"])
        for name in ("recipe_id", "parent_query_id", "original_operand_id"):
            if operand[name] is not None:
                _obs_forecast_name(operand[name])
        if (operand["operand_id"] != key or operand["frame_id"] not in scope["frames"] or
                operand["source_identity"] != "qualification-control" or type(operand["expected_multiplicity"]) is not int or
                operand["expected_multiplicity"] != 1 or operand["target_case_credit"] is not False or
                operand["role"] not in ("control", "derived", "readback") or
                operand["registration"] not in ("caller-source", "automatic-derived", "automatic-readback") or
                operand["required_material"] not in ("positive-box", "qualified-derived", "conditional-readback") or
                operand["direction"] not in ("ordered", "forward", "reverse")):
            raise ValueError("Observer forecast invalid operand binding")
        _obs_forecast_name(operand["occurrence_id"])
        _obs_forecast_name(operand["phase"])
        owners = _obs_forecast_ids(operand["physical_owner_ids"], "temporary owners")
        if not owners or owners != sorted(owners) or any(not x.startswith("CTRL_") for x in owners):
            raise ValueError("Observer forecast invalid control owners")
        _obs_forecast_ids(operand["live_membership"], "operand membership")
        if any(x not in scope["operands"] for x in operand["live_membership"]):
            raise ValueError("Observer forecast unknown membership")
        if operand["recipe_id"] is not None and operand["recipe_id"] not in scope["recipes"]:
            raise ValueError("Observer forecast unknown recipe")
        if operand["parent_query_id"] is not None and operand["parent_query_id"] not in scope["queries"]:
            raise ValueError("Observer forecast unknown parent")
        if operand["original_operand_id"] is not None and operand["original_operand_id"] not in scope["operands"]:
            raise ValueError("Observer forecast unknown original operand")
        _obs_forecast_source_ref(operand["source_record_ref"], scope)
    for key, query in scope["queries"].items():
        _obs_forecast_fields(query, {"query_id", "case_id", "subcase", "query_role", "operation", "ordered_operand_ids",
            "physical_owner_pair", "frame_id", "phase", "direction", "mask", "parent_query_id", "dependencies",
            "result_operand_id", "readback_operand_id", "proof_spec_ids", "group_id", "evidence_role", "target_case_credit"}, "query")
        for name in ("frame_id", "group_id", "result_operand_id", "readback_operand_id"):
            _obs_forecast_name(query[name])
        if query["parent_query_id"] is not None:
            _obs_forecast_name(query["parent_query_id"])
        if (query["query_id"] != key or query["case_id"] != "C03" or query["mask"] is not None or
                query["evidence_role"] != "observer-qualification" or query["target_case_credit"] is not False or
                query["operation"] not in ("COMMON", "CUT", "FUSE") or query["frame_id"] not in scope["frames"] or
                query["direction"] not in ("ordered", "forward", "reverse") or query["group_id"] not in scope["groups"]):
            raise ValueError("Observer forecast invalid query binding")
        for name in ("subcase", "query_role", "phase"):
            _obs_forecast_name(query[name])
        pair = query["ordered_operand_ids"]
        if type(pair) is not list or len(pair) != 2 or any(type(x) is not str or x not in scope["operands"] for x in pair):
            raise ValueError("Observer forecast invalid ordered pair")
        if query["physical_owner_pair"] != [scope["operands"][x]["physical_owner_ids"] for x in pair]:
            raise ValueError("Observer forecast wrong physical pair")
        for field in ("result_operand_id", "readback_operand_id"):
            if query[field] not in scope["operands"]:
                raise ValueError("Observer forecast unknown automatic output")
        if query["parent_query_id"] is not None and query["parent_query_id"] not in scope["queries"]:
            raise ValueError("Observer forecast invalid query parent")
        _obs_forecast_ids(query["proof_spec_ids"], "query proofs", 8)
        if any(x not in scope["proof_specs"] for x in query["proof_spec_ids"]):
            raise ValueError("Observer forecast unknown proof")
        if type(query["dependencies"]) is not list or len(query["dependencies"]) > 3:
            raise ValueError("Observer forecast invalid dependencies")
        seen = set()
        for dependency in query["dependencies"]:
            _obs_forecast_fields(dependency, {"query_id", "minimum"}, "dependency")
            dep = _obs_forecast_name(dependency["query_id"])
            if dep not in scope["queries"] or dep in seen or dependency["minimum"] not in ("committed-clean", "measurement-eligible"):
                raise ValueError("Observer forecast unknown/repeated dependency")
            seen.add(dep)
    _obs_forecast_acyclic({q: [d["query_id"] for d in x["dependencies"]] for q, x in scope["queries"].items()})
    for key, group in scope["groups"].items():
        _obs_forecast_fields(group, {"group_id", "primary_query_id", "query_ids", "forecast_nodes", "readback_policy",
            "summary_id", "summary_case_id", "summary_expanded_cap_bytes", "summary_gzip_cap_bytes"}, "group")
        roster = _obs_forecast_ids(group["query_ids"], "group query", 3)
        if (group["group_id"] != key or not roster or roster[0] != group["primary_query_id"] or
                type(group["forecast_nodes"]) is not int or group["forecast_nodes"] not in (1, 3) or
                group["forecast_nodes"] != len(roster) or group["summary_case_id"] != "C03" or
                group["summary_expanded_cap_bytes"] != 65536 or type(group["summary_expanded_cap_bytes"]) is not int or
                group["summary_gzip_cap_bytes"] != 131072 or type(group["summary_gzip_cap_bytes"]) is not int or
                group["readback_policy"] not in ("nonsuspect-only", "up-to-two-directed-comparisons", "qualification-directed-comparisons")):
            raise ValueError("Observer forecast invalid closure group")
        _obs_forecast_name(group["summary_id"])
        if (len(roster) == 1) != (group["readback_policy"] == "nonsuspect-only"):
            raise ValueError("Observer forecast policy/closure mismatch")
        for position, q in enumerate(roster):
            if q not in scope["queries"] or scope["queries"][q]["group_id"] != key:
                raise ValueError("Observer forecast group/query mismatch")
            if any(d["query_id"] in roster[position:] for d in scope["queries"][q]["dependencies"]):
                raise ValueError("Observer forecast non-topological closure")
        if len(roster) == 3:
            if any(scope["queries"][q]["operation"] != "CUT" or scope["queries"][q]["parent_query_id"] != roster[0] for q in roster[1:]):
                raise ValueError("Observer forecast invalid directed closure")
    for key, proof in scope["proof_specs"].items():
        _obs_forecast_fields(proof, {"proof_spec_id", "proof_rule", "allowed_mode", "query_id", "operation", "query_role",
            "direction", "ordered_operand_ids", "frame_key", "phase_key", "parameters"}, "proof spec")
        _obs_forecast_name(proof["query_id"])
        if proof["query_id"] not in scope["queries"]:
            raise ValueError("Observer forecast proof query unknown")
        query = scope["queries"][proof["query_id"]]
        if (proof["proof_spec_id"] != key or key not in query["proof_spec_ids"] or proof["allowed_mode"] != "qualification" or
                any(proof[x] != query[x] for x in ("operation", "query_role", "direction", "ordered_operand_ids")) or
                proof["frame_key"] != scope["frames"][query["frame_id"]] or proof["phase_key"] != query["phase"]):
            raise ValueError("Observer forecast proof binding mismatch")
        params, rule = proof["parameters"], proof["proof_rule"]
        if rule == "strict_axis_separation_v1":
            _obs_forecast_fields(params, {"axis", "order", "padding_scope_ref"}, "separation parameters")
            _obs_forecast_name(params["padding_scope_ref"])
            if proof["operation"] != "COMMON" or params["axis"] not in ("X", "Y", "Z") or params["order"] not in ("argument_before_tool", "tool_before_argument") or params["padding_scope_ref"] not in scope["padding"]:
                raise ValueError("Observer forecast invalid separation rule")
        elif rule == "box_containment_v1":
            _obs_forecast_fields(params, {"argument_recipe_ref", "tool_recipe_ref", "inclusive"}, "box parameters")
            if proof["operation"] != "CUT" or params["inclusive"] is not True:
                raise ValueError("Observer forecast invalid containment rule")
            for name in ("argument_recipe_ref", "tool_recipe_ref"):
                _obs_forecast_source_ref(params[name], scope)
                if params[name]["table"] != "recipes":
                    raise ValueError("Observer forecast invalid recipe proof")
        elif rule == "same_registered_instance_v1":
            _obs_forecast_fields(params, {"required_same_registration"}, "identity parameters")
            if proof["operation"] != "CUT" or params["required_same_registration"] is not True or query["ordered_operand_ids"][0] != query["ordered_operand_ids"][1]:
                raise ValueError("Observer forecast invalid identity rule")
        else:
            raise ValueError("Observer forecast unknown proof rule")
    for padding in scope["padding"].values():
        _obs_forecast_fields(padding, {"axis_padding_mm", "source"}, "padding")
        if type(padding["axis_padding_mm"]) is not list or len(padding["axis_padding_mm"]) != 3 or any(_obs_forecast_rational(x) < 0 for x in padding["axis_padding_mm"]) or type(padding["source"]) is not str or not padding["source"]:
            raise ValueError("Observer forecast invalid padding")
    return hashlib.sha256(raw + b"\n").hexdigest()


def _obs_forecast_source_ref(ref, scope):
    _obs_forecast_fields(ref, {"scope_path", "table", "record_id", "subrecord_sha256"}, "source record ref")
    if ref["scope_path"] != _obs_forecast_scope_path or ref["table"] not in ("operands", "queries", "proof_specs", "recipes", "frames", "groups"):
        raise ValueError("Observer forecast invalid source record ref")
    _obs_forecast_name(ref["record_id"])
    _obs_forecast_sha(ref["subrecord_sha256"])
    if ref["record_id"] not in scope[ref["table"]] or hashlib.sha256(_canonical(scope[ref["table"]][ref["record_id"]])).hexdigest() != ref["subrecord_sha256"]:
        raise ValueError("Observer forecast source subrecord changed")


def _obs_forecast_acyclic(graph):
    finished, active = set(), set()
    for key in graph:
        stack = [(key, False)]
        while stack:
            item, leaving = stack.pop()
            if leaving:
                active.remove(item)
                finished.add(item)
            elif item not in finished:
                if item in active or item not in graph:
                    raise ValueError("Observer forecast cyclic/missing dependency")
                active.add(item)
                stack.append((item, True))
                stack.extend((child, False) for child in reversed(graph[item]))


def _obs_forecast_limits(limits):
    _obs_forecast_fields(limits, _obs_forecast_defaults, "limits")
    for key, maximum in _obs_forecast_defaults.items():
        _obs_forecast_int(limits[key], key, 1, maximum)
    if limits["science_bytes"] <= 131072:
        raise ValueError("Observer forecast must preserve terminal reserve")


def _obs_forecast_ref(ref, limits):
    _obs_forecast_fields(ref, _obs_forecast_ref_fields, "blob ref")
    if ref["kind"] not in ("descriptor", "state", "diagnostic", "brep", "summary", "operations", "external"):
        raise ValueError("Observer forecast unknown blob kind")
    _obs_forecast_path(ref["path"])
    _obs_forecast_sha(ref["sha256"])
    _obs_forecast_sha(ref["expanded_sha256"])
    _obs_forecast_int(ref["compressed_bytes"], "compressed bytes", 1, limits["gzip_bytes"])
    _obs_forecast_int(ref["expanded_bytes"], "expanded bytes", 1, limits["case_expanded_bytes"])
    expected = ("rows/objects/" + ref["sha256"] + ".json.gz" if ref["kind"] == "summary" else
                "objects/" + ref["sha256"] + ".gz")
    if ref["path"] != expected:
        raise ValueError("Observer forecast blob path/content identity changed")
    return ref["kind"] + ":" + ref["expanded_sha256"]


def _obs_forecast_file_metadata(meta):
    _obs_forecast_fields(meta, {"bytes", "sha256"}, "metadata file")
    _obs_forecast_int(meta["bytes"], "metadata bytes", 1, 8388608)
    _obs_forecast_sha(meta["sha256"])


def _obs_forecast_index(envelope, limits):
    report, index, meta = envelope["store_audit"], envelope["index_document"], envelope["metadata_files"]
    _obs_forecast_fields(report, _obs_forecast_audit_fields, "store audit")
    _obs_forecast_fields(index, {"schema_version", "stage_id", "source_sha256", "attempt_id", "limits", "generation",
                               "blobs", "references", "shards", "operations", "journal_index"}, "index")
    _obs_forecast_fields(meta, {"index", "current", "rows_index"}, "metadata files")
    if type(index["schema_version"]) is not int or index["schema_version"] != 2 or index["stage_id"] != _obs_forecast_stage:
        raise ValueError("Observer forecast invalid store schema/stage")
    _obs_forecast_sha(index["source_sha256"])
    _obs_forecast_name(index["attempt_id"])
    _obs_forecast_int(index["generation"], "index generation")
    _obs_forecast_limits(index["limits"])
    if index["limits"] != limits:
        raise ValueError("Observer forecast limits/index mismatch")
    for name in ("index", "current"):
        _obs_forecast_file_metadata(meta[name])
    raw = _obs_forecast_bytes(index, 8388608, "index")
    if len(raw) != meta["index"]["bytes"] or hashlib.sha256(raw).hexdigest() != meta["index"]["sha256"]:
        raise ValueError("Observer forecast index metadata changed")
    raw_current = _obs_forecast_bytes(report["current"], 8388608, "current")
    if len(raw_current) != meta["current"]["bytes"] or hashlib.sha256(raw_current).hexdigest() != meta["current"]["sha256"]:
        raise ValueError("Observer forecast current metadata changed")
    if index["journal_index"] is None:
        if meta["rows_index"] is not None:
            raise ValueError("Observer forecast unbound Journal index")
    else:
        jr = index["journal_index"]
        _obs_forecast_fields(jr, {"path", "bytes", "sha256"}, "Journal receipt")
        _obs_forecast_file_metadata({"bytes": jr["bytes"], "sha256": jr["sha256"]})
        if jr["path"] != "rows/index.json" or meta["rows_index"] is None:
            raise ValueError("Observer forecast missing Journal receipt")
        _obs_forecast_file_metadata(meta["rows_index"])
        if {k: jr[k] for k in ("bytes", "sha256")} != meta["rows_index"]:
            raise ValueError("Observer forecast Journal metadata changed")
    booleans = {"storage_valid", "native_qualified", "whole_hardware_qualified", "whole_vehicle_qualified", "committed_prefix_valid", "incomplete", "auto_resume"}
    for name in booleans:
        if type(report[name]) is not bool:
            raise ValueError("Observer forecast invalid audit boolean")
    for name in _obs_forecast_audit_fields - booleans - {"shards", "current", "per_case_shards", "per_case_unique_expanded_bytes", "tail", "unindexed_files"}:
        _obs_forecast_int(report[name], "audit " + name)
    for name in ("per_case_shards", "per_case_unique_expanded_bytes"):
        if type(report[name]) is not dict:
            raise ValueError("Observer forecast invalid case counters")
        for case, size in report[name].items():
            _obs_forecast_case(case)
            _obs_forecast_int(size, "case counter")
    _obs_forecast_fields(report["tail"], {"classification", "bytes", "sha256"}, "tail")
    if report["tail"]["classification"] not in ("none", "torn", "unadvertised"):
        raise ValueError("Observer forecast invalid tail class")
    _obs_forecast_int(report["tail"]["bytes"], "tail bytes")
    _obs_forecast_sha(report["tail"]["sha256"])
    if (type(report["unindexed_files"]) is not list or any(type(x) is not str for x in report["unindexed_files"]) or
            len(set(report["unindexed_files"])) != len(report["unindexed_files"])):
        raise ValueError("Observer forecast invalid unindexed inventory")
    for path in report["unindexed_files"]:
        _obs_forecast_path(path)
    if type(index["blobs"]) is not dict or type(index["references"]) is not list or type(index["operations"]) is not dict or type(index["shards"]) is not list:
        raise ValueError("Observer forecast invalid index tables")
    nodes, graph, paths, expanded_sizes = index["blobs"], {}, {}, {}
    for key, node in nodes.items():
        _obs_forecast_fields(node, {"ref", "links"}, "blob node")
        if _obs_forecast_ref(node["ref"], limits) != key:
            raise ValueError("Observer forecast blob ID changed")
        links = node["links"]
        if type(links) is not list or len(links) > 16 or any(type(x) is not str or x not in nodes for x in links) or len(set(links)) != len(links):
            raise ValueError("Observer forecast invalid DAG links")
        graph[key] = links
        ref = node["ref"]
        identity = (ref["sha256"], ref["compressed_bytes"])
        if ref["path"] in paths and paths[ref["path"]] != identity:
            raise ValueError("Observer forecast physical alias changed")
        paths[ref["path"]] = identity
        old_size = expanded_sizes.setdefault(ref["expanded_sha256"], ref["expanded_bytes"])
        if old_size != ref["expanded_bytes"]:
            raise ValueError("Observer forecast inconsistent expanded identity")
    _obs_forecast_acyclic(graph)
    payloads, case_roots = [], {}
    for row in index["references"]:
        if type(row) is not dict or set(row) not in ({"case_id", "blob_id"}, {"case_id", "blob_id", "op_id", "phase"}):
            raise ValueError("Observer forecast invalid logical ref")
        _obs_forecast_case(row["case_id"])
        if type(row["blob_id"]) is not str or row["blob_id"] not in nodes:
            raise ValueError("Observer forecast unregistered logical ref")
        if "op_id" in row:
            _obs_forecast_name(row["op_id"])
            if row["op_id"] not in index["operations"] or row["phase"] not in ("BEGIN", "RESULT"):
                raise ValueError("Observer forecast unknown logical operation")
        ref = nodes[row["blob_id"]]["ref"]
        payloads.append((row["case_id"], ref["expanded_sha256"], ref["expanded_bytes"]))
        case_roots.setdefault(row["case_id"], set()).add(row["blob_id"])
    for case, roots in case_roots.items():
        visited, pending = set(), list(roots)
        while pending:
            key = pending.pop()
            if key in visited:
                continue
            visited.add(key)
            for child in graph[key]:
                ref = nodes[child]["ref"]
                payloads.append((case, ref["expanded_sha256"], ref["expanded_bytes"]))
                pending.append(child)
    shard_fields = {"case_id", "shard_id", "kind", "state", "path", "bytes", "sha256", "frame_count", "last_frame_sha256", "ref"}
    shards, counts, active, shard_map = index["shards"], {}, {}, {}
    for position, shard in enumerate(shards):
        _obs_forecast_fields(shard, shard_fields, "shard")
        case = _obs_forecast_case(shard["case_id"])
        if shard["shard_id"] != case + "-" + str(position).zfill(2) or shard["kind"] not in ("operations", "summary", "external") or shard["state"] not in ("ACTIVE", "SEALED"):
            raise ValueError("Observer forecast invalid shard identity")
        _obs_forecast_path(shard["path"])
        _obs_forecast_int(shard["bytes"], "shard bytes", 1, limits["detail_expanded_bytes"])
        _obs_forecast_sha(shard["sha256"])
        _obs_forecast_sha(shard["last_frame_sha256"])
        _obs_forecast_int(shard["frame_count"], "frame count", 0, 65536 // 36)
        counts[case] = counts.get(case, 0) + 1
        shard_map[shard["shard_id"]] = shard
        if shard["state"] == "ACTIVE":
            if shard["kind"] != "operations" or shard["ref"] is not None or case in active or shard["path"] != "ledgers/" + shard["shard_id"] + ".ops":
                raise ValueError("Observer forecast invalid active ledger")
            active[case] = shard
        else:
            key = _obs_forecast_ref(shard["ref"], limits)
            if key not in nodes or nodes[key]["ref"] != shard["ref"] or shard["path"] != shard["ref"]["path"] or shard["kind"] != shard["ref"]["kind"] or shard["bytes"] != shard["ref"]["expanded_bytes"] or shard["sha256"] != shard["ref"]["expanded_sha256"]:
                raise ValueError("Observer forecast sealed shard changed")
        if shard["kind"] == "operations":
            if shard["bytes"] < 10 or shard["frame_count"] < 1:
                raise ValueError("Observer forecast empty operation ledger")
            payloads.append((case, shard["sha256"], shard["bytes"]))
        elif shard["frame_count"] != 0:
            raise ValueError("Observer forecast nonoperation frames")
    sequences, running = {}, []
    for key, receipt in index["operations"].items():
        _obs_forecast_name(key)
        _obs_forecast_fields(receipt, _obs_forecast_receipt_fields, "operation receipt")
        _obs_forecast_name(receipt["shard_id"])
        if receipt["op_id"] != key or receipt["state"] not in ("RUNNING", "COMMITTED") or receipt["shard_id"] not in shard_map:
            raise ValueError("Observer forecast invalid operation receipt")
        shard = shard_map[receipt["shard_id"]]
        _obs_forecast_int(receipt["committed_bytes"], "committed bytes", 1, shard["bytes"])
        _obs_forecast_int(receipt["frame_seq"], "receipt frame", 0, shard["frame_count"] - 1)
        _obs_forecast_sha(receipt["prefix_sha256"])
        if receipt["case_id"] != shard["case_id"] or shard["kind"] != "operations":
            raise ValueError("Observer forecast receipt owner changed")
        span = [receipt["frame_seq"]]
        if receipt["state"] == "COMMITTED":
            if receipt["frame_seq"] % 2 != 1:
                raise ValueError("Observer forecast invalid RESULT sequence")
            span.insert(0, receipt["frame_seq"] - 1)
        else:
            if receipt["frame_seq"] % 2 != 0:
                raise ValueError("Observer forecast invalid BEGIN sequence")
            running.append(key)
        sequences.setdefault(receipt["shard_id"], []).extend(span)
    for shard in shards:
        if shard["kind"] == "operations" and sorted(sequences.get(shard["shard_id"], [])) != list(range(shard["frame_count"])):
            raise ValueError("Observer forecast omitted/repeated operation frames")
    current = report["current"]
    if current is not None:
        _obs_forecast_fields(current, _obs_forecast_receipt_fields | {"index_generation"}, "current")
        _obs_forecast_name(current["op_id"])
        if current["index_generation"] != index["generation"] or type(current["index_generation"]) is not int or current["op_id"] not in index["operations"]:
            raise ValueError("Observer forecast current identity changed")
        bound = {k: x for k, x in current.items() if k != "index_generation"}
        if bound["state"] == "SEALED":
            bound["state"] = "COMMITTED"
        if bound != index["operations"][current["op_id"]]:
            raise ValueError("Observer forecast current receipt changed")
    elif index["operations"]:
        raise ValueError("Observer forecast missing current receipt")
    per_case, aggregate = {}, {}
    for case, digest, size in payloads:
        if digest in aggregate and aggregate[digest] != size:
            raise ValueError("Observer forecast payload identity changed")
        per_case.setdefault(case, {})[digest] = size
        aggregate[digest] = size
    expected = {"detail_shards": len(shards), "per_case_shards": counts, "blob_count": len(nodes),
        "unique_compressed_bytes": sum(x[1] for x in paths.values()),
        "aggregate_unique_expanded_bytes": sum(aggregate.values()),
        "per_case_unique_expanded_bytes": {c: sum(x.values()) for c, x in per_case.items()},
        "logical_reference_count": len(payloads), "logical_expanded_bytes": sum(x[2] for x in payloads)}
    if report["shards"] != shards or any(report[k] != value for k, value in expected.items()):
        raise ValueError("Observer forecast audited counters/index mismatch")
    if report["physical_bytes"] != report["science_bytes"] + report["terminal_physical_bytes"] or report["peak_physical_bytes"] < report["physical_bytes"] or report["peak_science_bytes"] < report["science_bytes"]:
        raise ValueError("Observer forecast inconsistent physical counters")
    minimum_science = meta["index"]["bytes"] + meta["current"]["bytes"] + (meta["rows_index"]["bytes"] if meta["rows_index"] else 0) + expected["unique_compressed_bytes"] + sum(s["bytes"] for s in active.values())
    if report["science_bytes"] < minimum_science or (report["storage_valid"] and report["science_bytes"] != minimum_science):
        raise ValueError("Observer forecast physical inventory/index mismatch")
    if report["storage_valid"] and (report["unindexed_files"] or report["tail"]["bytes"] or not report["committed_prefix_valid"]):
        raise ValueError("Observer forecast inconsistent storage-valid flag")
    return index, report, active.get("C03"), per_case, aggregate, running


def _obs_forecast_template_ref(kind="state"):
    return {"kind": kind, "path": "objects/" + "f" * 64 + ".gz", "sha256": "f" * 64,
            "compressed_bytes": 131072, "expanded_sha256": "e" * 64, "expanded_bytes": 65536}


def _obs_forecast_templates(scope, group, index, limits):
    reasons = set()
    # Source-bound maximum frame/index templates; these encode sizing probes,
    # never native facts, proof authority or operation success.
    longest = "diagnostic:" + "f" * 64
    node = {"ref": _obs_forecast_template_ref(), "links": [longest] * 16}
    logical = {"case_id": "C03", "blob_id": longest, "op_id": "q" * 64, "phase": "RESULT"}
    if len(_canonical(node)) > 2048 or len(_canonical(logical)) > 256 or 15 * 2048 + 64 * 256 + 8192 > 65536:
        reasons.add("INDEX_TEMPLATE_LIMIT")
    frame = {"schema_version": 2, "stage_id": _obs_forecast_stage, "source_sha256": _obs_forecast_anchor,
             "attempt_id": "a" * 64, "case_id": "C03", "shard_id": "C03-47", "frame_seq": 1826,
             "op_id": "q" * 64, "phase": "BEGIN", "previous_frame_sha256": "f" * 64, "refs": [longest] * 16}
    first = len(_canonical(frame)) + 36
    frame["phase"] = "RESULT"
    if first + len(_canonical(frame)) + 36 > 4096:
        reasons.add("FRAME_TEMPLATE_LIMIT")
    # Fixed accepted-output section partition: complete capture cannot exceed
    # these slots. Native observer must prepare its concrete source-bound
    # templates and enforce every actual section before retention/Perform.
    if 40960 + 12288 + 6144 + 2048 + 2048 > 65536:
        reasons.add("SHAPE_ENVELOPE_TEMPLATE_LIMIT")
    section = {"blob": _obs_forecast_template_ref(), "section": "native_state", "section_sha256": "e" * 64}
    source = {"scope_path": _obs_forecast_scope_path, "table": "queries", "record_id": "q" * 64, "subrecord_sha256": "e" * 64}
    state_key = {"operand_id": "o" * 64, "registration_id": "r" * 64, "source_record_ref": source,
                 "native_state_ref": section, "raw_brep_ref": _obs_forecast_template_ref("brep"),
                 "lineage": {"kind": "readback", "parent_query_id": "q" * 64, "result_operand_id": None,
                             "original_registration_id": "r" * 64, "exact_retained_input_brep_ref": _obs_forecast_template_ref("brep")}}
    receipt = {"attempt_id": "a" * 64, "state": "COMMITTED", "case_id": "C03", "op_id": "q" * 64,
               "shard_id": "C03-47", "frame_seq": 1826, "committed_bytes": 65536, "prefix_sha256": "f" * 64}
    rows = []
    for query_id in group["query_ids"]:
        query = scope["queries"][query_id]
        proof_results = []
        for spec_id in query["proof_spec_ids"]:
            spec = scope["proof_specs"][spec_id]
            binding = {"mode": "qualification", "evidence_role": "observer-qualification", "target_case_credit": False,
                "observer_scope_sha256": "f" * 64, "case_plan_sha256": None, "case_plan_absence_reason": "qualification-only",
                "case_id": "C03", "query_id": "q" * 64, "operation": query["operation"], "query_role": query["query_role"],
                "direction": query["direction"], "argument_state_key": state_key, "tool_state_key": state_key,
                "world_frame_key": scope["frames"][query["frame_id"]], "phase_key": "p" * 64,
                "parent_observation_id": "o" * 64, "producer_receipt_ref": _obs_forecast_template_ref("descriptor"),
                "owning_boolean_state_ref": _obs_forecast_template_ref(), "operation_receipt_ref": receipt}
            proof = {"schema_version": 1, "proof_rule": spec["proof_rule"], "source_proof_spec_ref": {**source, "table": "proof_specs"},
                     "binding": binding, "fact_refs": {"argument_box_conformance_ref": section, "tool_box_conformance_ref": section},
                     "proof_ref_sha256": "f" * 64}
            proof_results.append({"proof_ref": proof, "valid": False, "reason_codes": ["UNQUALIFIED_READBACK", "MISSING_DEPENDENCY", "STORAGE_INVALID"]})
        rows.append({"query_id": query_id, "observation_id": "o" * 64, "operation_receipt_ref": receipt, "status": "incomplete",
                     "classification": "valid-empty-material", "signed_volume_mm3": -2.2250738585072014e-308,
                     "proof_results": proof_results, "dependency_receipts": [receipt] * 3,
                     "reason_codes": ["UNQUALIFIED_READBACK", "MISSING_DEPENDENCY", "STORAGE_INVALID"],
                     "observation_refs": {"boolean_state_ref": _obs_forecast_template_ref(), "diagnostics_ref": _obs_forecast_template_ref("diagnostic"),
                                          "result_state_key": state_key, "readback_state_key": state_key}})
    summary = {"schema_version": 1, "record_kind": "pv071-observer-group-summary", "mode": "qualification",
               "evidence_role": "observer-qualification", "target_case_credit": False, "case_id": "C03", "group_id": group["group_id"],
               "observer_scope_sha256": "f" * 64, "producer_receipt_ref": _obs_forecast_template_ref("descriptor"),
               "rows": rows, "native_case_completion": False}
    if len(_canonical(summary)) > min(65536, limits["detail_expanded_bytes"]):
        reasons.add("SUMMARY_TEMPLATE_LIMIT")
    return reasons


def forecast_observation_storage(observer_scope, query_id, *, audit, limits):
    """Pure bounded storage forecast; not source authentication or host admission."""
    scope_digest = _obs_forecast_scope(observer_scope)
    _obs_forecast_name(query_id, "query")
    if query_id not in observer_scope["queries"]:
        raise ValueError("Observer forecast unknown query scope")
    _obs_forecast_limits(limits)
    _obs_forecast_fields(audit, {"schema_version", "store_audit", "index_document", "metadata_files", "scope_sha256", "input_root_refs"}, "audit envelope")
    if type(audit["schema_version"]) is not int or audit["schema_version"] != 1:
        raise ValueError("Observer forecast invalid audit schema")
    _obs_forecast_sha(audit["scope_sha256"])
    index, report, active, per_case, aggregate, running = _obs_forecast_index(audit, limits)
    roots = audit["input_root_refs"]
    if type(roots) is not list or len(roots) > 16:
        raise ValueError("Observer forecast invalid input roots")
    root_keys = []
    for ref in roots:
        key = _obs_forecast_ref(ref, limits)
        if key not in index["blobs"] or index["blobs"][key]["ref"] != ref or key in root_keys:
            raise ValueError("Observer forecast unknown/repeated input ref")
        root_keys.append(key)
    group = observer_scope["groups"][observer_scope["queries"][query_id]["group_id"]]
    remaining = [q for q in group["query_ids"] if index["operations"].get(q, {}).get("state") != "COMMITTED"]
    n = len(remaining)
    reasons = _obs_forecast_templates(observer_scope, group, index, limits)
    if query_id not in remaining:
        reasons.add("QUERY_REPLAY")
    if n not in (1, 2, 3):
        reasons.add("UNSUPPORTED_CLOSURE")
    if running:
        reasons.add("RUNNING_OPERATION")
    if (not report["storage_valid"] or not report["committed_prefix_valid"] or report["tail"]["bytes"] or report["unindexed_files"] or len(running) > 1):
        reasons.add("STORAGE_INVALID")
    if (scope_digest != _obs_forecast_scope_pin or audit["scope_sha256"] != scope_digest or
            observer_scope["project_source_sha256"] != _obs_forecast_anchor or index["source_sha256"] != _obs_forecast_anchor or
            any(report[x] for x in ("native_qualified", "whole_hardware_qualified", "whole_vehicle_qualified", "auto_resume"))):
        reasons.add("SOURCE_PROFILE_MISMATCH")
    pending, visited, incoming = list(root_keys), set(), {}
    while pending:
        key = pending.pop()
        if key in visited:
            continue
        visited.add(key)
        node = index["blobs"][key]
        ref = node["ref"]
        incoming[ref["expanded_sha256"]] = ref["expanded_bytes"]
        pending.extend(node["links"])
    if any(digest not in aggregate for digest in incoming):
        reasons.add("STORAGE_INVALID")
    reachable = sum(size for digest, size in incoming.items() if digest not in per_case.get("C03", {}))
    meta = audit["metadata_files"]
    i0, j0 = meta["index"]["bytes"], meta["current"]["bytes"]
    k0 = meta["rows_index"]["bytes"] if meta["rows_index"] else 0
    imax, jmax, kmax = i0 + n * 65536 + 16384, 4096, k0 + 4096
    rotation = active is not None and active["bytes"] + n * 4096 > limits["detail_expanded_bytes"]
    new_ledger = int(active is None or rotation)
    growth = n * 4096 + (10 if new_ledger else 0)
    if j0 > jmax:
        reasons.add("CURRENT_METADATA_LIMIT")
    if limits["detail_expanded_bytes"] < 4096 or (new_ledger and growth > limits["detail_expanded_bytes"]):
        reasons.add("FRAME_TEMPLATE_LIMIT")
    if limits["gzip_bytes"] < 262144:
        reasons.add("COMPONENT_GZIP_LIMIT")
    additional = n * 1925120 + 131072 + (262144 if rotation else 0) + growth + 2 * imax + 2 * jmax + 2 * kmax
    case_extra = n * 999424 + growth + 65536 + reachable
    aggregate_extra = n * 999424 + growth + 65536
    checks = ((report["science_bytes"] + additional > limits["science_bytes"] - 131072, "SCIENCE_HEADROOM"),
              (report["physical_bytes"] + additional + 8192 > limits["science_bytes"], "TOTAL_HEADROOM"),
              (report["terminal_physical_bytes"] + 8192 > 131072, "TERMINAL_HEADROOM"),
              (report["detail_shards"] + new_ledger + 1 > limits["total_shards"], "GLOBAL_SHARDS"),
              (report["per_case_shards"].get("C03", 0) + new_ledger + 1 > limits["case_shards"], "CASE_SHARDS"),
              (report["per_case_unique_expanded_bytes"].get("C03", 0) + case_extra > limits["case_expanded_bytes"], "CASE_EXPANSION"),
              (report["aggregate_unique_expanded_bytes"] + aggregate_extra > limits["aggregate_expanded_bytes"], "AGGREGATE_EXPANSION"))
    reasons.update(code for condition, code in checks if condition)
    token = hashlib.sha256(_obs_forecast_bytes({"observer_scope": observer_scope, "query_id": query_id,
        "audit": audit, "limits": limits}, 33554432, "baseline")).hexdigest()
    return {"schema_version": 1, "profile": "observer-box-qualification-v1", "query_id": query_id,
            "admitted": not reasons, "reason_codes": sorted(reasons), "baseline_token": token,
            "remaining_query_ids": remaining, "n": n, "additional_science_bytes": additional,
            "additional_case_expanded_bytes": case_extra, "additional_aggregate_expanded_bytes": aggregate_extra,
            "new_ledger_slots": new_ledger, "new_summary_slots": 1, "rotation": rotation,
            "terms": {"I0": i0, "J0": j0, "K0": k0, "Imax": imax, "Jmax": jmax, "Kmax": kmax,
                      "ledger_growth": growth, "rotation_bytes": 262144 if rotation else 0,
                      "native_gzip_bytes": n * 1925120, "summary_gzip_bytes": 131072,
                      "reachable_new_case_expanded_bytes": reachable}}


# Append after the pure forecast fragment. Native imports remain inside the
# authenticated factory. This file itself must never be imported as a module.


def _obs_native_sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _obs_native_fail(stage, message, observation=None, forecast=None):
    failure = NativeFailure(message)
    failure.stage = stage
    failure.observation_ref = deepcopy(observation)
    failure.forecast = deepcopy(forecast)
    return failure


def _obs_native_closed(value, fields, name):
    if type(value) is not dict or set(value) != set(fields):
        raise ValueError("Invalid " + name + " fields")
    return value


def _obs_native_proof_binding_record(value):
    """The exact closed V4 ProofBinding map; it has no schema/kind fields."""
    _obs_native_closed(value, ("mode", "evidence_role", "target_case_credit", "observer_scope_sha256",
        "case_plan_sha256", "case_plan_absence_reason", "case_id", "query_id", "operation", "query_role",
        "direction", "argument_state_key", "tool_state_key", "world_frame_key", "phase_key",
        "parent_observation_id", "producer_receipt_ref", "owning_boolean_state_ref", "operation_receipt_ref"),
        "ProofBinding")
    return value


def _obs_native_topology_decode(value):
    _obs_native_closed(value, ("encoding", "rows", "count", "expanded_sha256"), "TopologyTuples")
    if (value["encoding"] != "pv071-topology-tuples-v1" or type(value["count"]) is not int or
            not 1 <= value["count"] <= 192 or type(value["rows"]) is not list or
            len(value["rows"]) != value["count"] or type(value["expanded_sha256"]) is not str or
            not re.fullmatch(r"[0-9a-f]{64}", value["expanded_sha256"])):
        raise ValueError("Invalid topology tuple tag/count/hash")
    rows = []
    types = {"TopAbs_" + k for k in ("COMPOUND", "COMPSOLID", "SOLID", "SHELL", "FACE", "WIRE", "EDGE", "VERTEX", "SHAPE")}
    orientations = {"TopAbs_Orientation.TopAbs_" + k for k in ("FORWARD", "REVERSED", "INTERNAL", "EXTERNAL")}
    for packed in value["rows"]:
        if type(packed) is not list or len(packed) != 5:
            raise ValueError("Topology tuple must contain exactly five fields")
        kind, orientation, placement, flags, tolerance = packed
        if type(kind) is not str or type(orientation) is not str or kind not in types or orientation not in orientations:
            raise ValueError("Unknown topology type/orientation spelling")
        if (type(placement) is not list or len(placement) != 3 or
                any(type(row) is not list or len(row) != 4 or
                    any(type(x) is not float or not math.isfinite(x) for x in row) for row in placement)):
            raise ValueError("Topology placement must retain actual finite binary64 floats")
        if type(flags) is not list or len(flags) != 7 or any(type(x) is not bool for x in flags):
            raise ValueError("Topology flags must retain seven actual booleans")
        row = {"type": kind, "orientation": orientation, "placement": deepcopy(placement), "flags": list(flags)}
        if kind in ("TopAbs_FACE", "TopAbs_EDGE", "TopAbs_VERTEX"):
            if type(tolerance) is not str:
                raise ValueError("Native entity tolerance is missing")
            try:
                number = float.fromhex(tolerance)
            except (ValueError, OverflowError) as exc:
                raise ValueError("Native tolerance is not binary64 hex") from exc
            if not math.isfinite(number) or number < 0 or number.hex() != tolerance:
                raise ValueError("Native tolerance hex is not canonical/finite/nonnegative")
            row["tolerance_mm_hex"] = tolerance
        elif tolerance is not None:
            raise ValueError("Non-entity topology tuple has an unexpected tolerance")
        rows.append(row)
    expanded = _canonical(rows)
    if len(expanded) > 65536:
        raise ValueError("Reconstructed canonical topology exceeds65536 bytes")
    if _obs_native_sha(expanded) != value["expanded_sha256"]:
        raise ValueError("Reconstructed topology full-row SHA changed")
    return rows


def _obs_native_topology_encode(rows):
    if type(rows) is not list:
        raise ValueError("Native topology rows must be a list")
    expanded = _canonical(rows)
    if len(expanded) > 65536:
        raise ValueError("Reconstructed canonical topology exceeds65536 bytes")
    result = {"encoding": "pv071-topology-tuples-v1", "rows": [], "count": len(rows),
              "expanded_sha256": _obs_native_sha(expanded)}
    for row in rows:
        expected = {"type", "orientation", "placement", "flags"}
        if type(row) is dict and row.get("type") in ("TopAbs_FACE", "TopAbs_EDGE", "TopAbs_VERTEX"):
            expected.add("tolerance_mm_hex")
        _obs_native_closed(row, expected, "NativeTopologyRow")
        result["rows"].append([row["type"], row["orientation"], deepcopy(row["placement"]),
                               deepcopy(row["flags"]), row.get("tolerance_mm_hex")])
    decoded = _obs_native_topology_decode(result)
    if _canonical(decoded) != _canonical(rows):
        raise ValueError("Native topology tuple codec did not round-trip exactly")
    return result


def _obs_native_file(path, cap=65536):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= cap:
        raise ValueError("Missing, linked or oversized observer file")
    raw = path.read_bytes()
    if not 0 < len(raw) <= cap:
        raise ValueError("Observer file changed while reading")
    return raw


def _obs_native_pin(pin, *, repository=True, cap=1048576):
    _obs_native_closed(pin, ("path", "bytes", "sha256"), "FilePin")
    if (type(pin["bytes"]) is not int or not 0 < pin["bytes"] <= cap or
            type(pin["sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])):
        raise ValueError("Invalid observer FilePin")
    path = Path(pin["path"])
    if repository:
        if path.is_absolute() or any(x in (".", "..") for x in path.parts):
            raise ValueError("Observer FilePin path escapes source")
        path = _ROOT / path
        if not path.resolve().is_relative_to(_ROOT.resolve()):
            raise ValueError("Observer source path escapes repository")
    raw = _obs_native_file(path, cap)
    if len(raw) != pin["bytes"] or _obs_native_sha(raw) != pin["sha256"]:
        raise ValueError("Observer FilePin content changed: " + pin["path"])
    return raw


def _obs_native_imports():
    from OCP.BRepAdaptor import BRepAdaptor_Surface, BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_SurfaceType, GeomAbs_CurveType
    from build123d.persistence import deserialize_shape
    return locals()


def _obs_native_store_ready(store):
    audit = store.audit()
    if (type(audit) is not dict or "current" not in audit or audit.get("storage_valid") is not True or
            audit.get("committed_prefix_valid") is not True):
        raise ValueError("Observer requires valid actual storage and committed prefix")
    current = audit.get("current")
    if current is not None and (type(current) is not dict or current.get("state") != "COMMITTED"):
        raise ValueError("Observer cannot load with a RUNNING/unresolved operation")
    return audit


def _obs_native_outer_context(producer, receipt_path, source_report, admission_report, policy):
    """Consistency with the guarded consuming process, not JSON self-authentication.

    Only the immutable outer first-push checker may supply these files/environment.
    It must also recheck provider job identity, Git history and wheel ownership;
    no environment variable or self-reported hex string substitutes for that gate.
    """
    import sys as _obs_native_sys
    receipt_path = Path(receipt_path).resolve()
    output = receipt_path.parent.parent
    if (receipt_path.name != "observer-producer.json" or receipt_path.parent.name != "reports" or
            not output.is_relative_to((_ROOT / ".tools").resolve()) or
            Path(_obs_native_sys.prefix).resolve() != output / "toolchain/venv" or
            _obs_native_sys.flags.no_user_site != 1 or _obs_native_sys.dont_write_bytecode is not True):
        raise ValueError("Observer is outside its guarded private-runtime/report paths")
    for name, fixed in (("source_verification_ref", "source-verification.json"),
                        ("admission_receipt_ref", "tests-check.json")):
        if Path(producer[name]["path"]).resolve() != output / "reports" / fixed:
            raise ValueError("Observer external receipt is outside its actual guarded phase")
    if (type(source_report) is not dict or source_report.get("source_verified") is not True or
            any(source_report.get(field) != producer[pinned] for field, pinned in
                (("producer", "producer_commit"), ("execution", "execution_commit"),
                 ("producer_tree", "producer_tree"), ("execution_tree", "execution_tree")))):
        raise ValueError("Observer source verification does not bind actual producer/execution")
    expected_inputs = {pin["path"]: {"bytes": pin["bytes"], "sha256": pin["sha256"]}
                       for pin in producer["source_files"]}
    if _canonical(source_report.get("inputs")) != _canonical(expected_inputs) or type(admission_report) is not dict or admission_report.get("status") != "ready":
        raise ValueError("Observer checked source inventory/admission receipt mismatch")
    required_env = {"GITHUB_REPOSITORY": producer["repository"], "RUNNER_ENVIRONMENT": "github-hosted",
                    "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64", "GITHUB_EVENT_NAME": "push",
                    "GITHUB_RUN_ID": producer["run_id"], "GITHUB_RUN_ATTEMPT": "1",
                    "GITHUB_SHA": producer["execution_commit"], "PV071_REQUIRE_NATIVE": "1",
                    "GITHUB_REF": "refs/heads/ci/pv071-observer-" + producer["producer_commit"]}
    if any(os.environ.get(k) != v for k, v in required_env.items()):
        raise ValueError("Observer consuming process differs from the guarded hosted profile")
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        raise ValueError("Observer guarded event is unavailable")
    event = _closure_json(_obs_native_file(event_path, 1048576))
    if (event.get("created") is not True or event.get("deleted") is not False or event.get("forced") is not False or
            event.get("before") != "0" * 40 or event.get("after") != producer["execution_commit"]):
        raise ValueError("Observer requires actual first-created non-forced push context")
    # This is the existing default shared dispatcher tests-phase naming contract,
    # not the provider's numeric job ID and not a worker-specific state override.
    state = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "autonomousrover-dispatch"
    job_id = "pv071-native-ci-" + producer["run_id"] + "-tests"
    checkpoint_path = state / "jobs" / job_id / "checkpoint.json"
    checkpoint = _closure_json(_obs_native_file(checkpoint_path, 1048576))
    scratch = os.environ.get("TMPDIR")
    if (checkpoint.get("status") != "running" or checkpoint.get("job_id") != job_id or
            Path(checkpoint.get("workspace", "")).resolve() != _ROOT.resolve() or
            _canonical(checkpoint.get("policy")) != _canonical(policy) or checkpoint.get("process_group") != os.getpgid(0) or
            not scratch or Path(checkpoint.get("scratch_path", "")).resolve() != Path(scratch).resolve() or
            not Path(scratch).resolve().is_relative_to(checkpoint_path.parent.resolve())):
        raise ValueError("Observer is outside the actual live shared tests reservation")
    return Path(_obs_native_sys.prefix).resolve() / "lib/python3.11/site-packages"


# Closed exact-version public wrapper domain; source recipes are verified at
# runtime, not inferred from wheel CRCs or a public-name prefix.
_OBS_NATIVE_PUBLIC071 = tuple("""
    OCP.AIS OCP.APIHeaderSection OCP.Adaptor2d OCP.Adaptor3d OCP.AdvApp2Var OCP.AdvApprox OCP.AppBlend
    OCP.AppCont OCP.AppDef OCP.AppParCurves OCP.AppStd OCP.AppStdL OCP.Approx OCP.Aspect OCP.BOPAlgo
    OCP.BOPDS OCP.BOPTools OCP.BRep OCP.BRepAdaptor OCP.BRepAlgo OCP.BRepAlgoAPI OCP.BRepApprox
    OCP.BRepBlend OCP.BRepBndLib OCP.BRepBuilderAPI OCP.BRepCheck OCP.BRepClass OCP.BRepClass3d
    OCP.BRepExtrema OCP.BRepFeat OCP.BRepFill OCP.BRepFilletAPI OCP.BRepGProp OCP.BRepIntCurveSurface
    OCP.BRepLProp OCP.BRepLib OCP.BRepMAT2d OCP.BRepMesh OCP.BRepOffset OCP.BRepOffsetAPI OCP.BRepPrim
    OCP.BRepPrimAPI OCP.BRepProj OCP.BRepSweep OCP.BRepToIGES OCP.BRepToIGESBRep OCP.BRepTools
    OCP.BRepTopAdaptor OCP.BSplCLib OCP.BSplSLib OCP.BVH OCP.BiTgte OCP.BinDrivers OCP.BinLDrivers
    OCP.BinMDF OCP.BinMDataStd OCP.BinMDataXtd OCP.BinMDocStd OCP.BinMFunction OCP.BinMNaming OCP.BinObjMgt
    OCP.BinTObjDrivers OCP.BinTools OCP.BinXCAFDrivers OCP.Bisector OCP.Blend OCP.BlendFunc OCP.Bnd
    OCP.BndLib OCP.CDF OCP.CDM OCP.CPnts OCP.CSLib OCP.ChFi2d OCP.ChFi3d OCP.ChFiDS OCP.Contap OCP.Convert
    OCP.DE OCP.Draft OCP.DsgPrs OCP.ElCLib OCP.ElSLib OCP.Expr OCP.ExprIntrp OCP.Extrema OCP.FEmTool
    OCP.FSD OCP.FairCurve OCP.FilletSurf OCP.Font OCP.GC OCP.GCE2d OCP.GCPnts OCP.GProp OCP.GccAna
    OCP.GccEnt OCP.GccInt OCP.Geom OCP.Geom2d OCP.Geom2dAPI OCP.Geom2dAdaptor OCP.Geom2dConvert
    OCP.Geom2dEvaluator OCP.Geom2dGcc OCP.Geom2dHatch OCP.Geom2dInt OCP.Geom2dLProp OCP.Geom2dToIGES
    OCP.GeomAPI OCP.GeomAbs OCP.GeomAdaptor OCP.GeomConvert OCP.GeomEvaluator OCP.GeomFill OCP.GeomInt
    OCP.GeomLProp OCP.GeomLib OCP.GeomPlate OCP.GeomProjLib OCP.GeomToIGES OCP.GeomToStep OCP.GeomTools
    OCP.Graphic3d OCP.HLRAlgo OCP.HLRAppli OCP.HLRBRep OCP.HLRTopoBRep OCP.Hatch OCP.HatchGen OCP.Hermit
    OCP.IFGraph OCP.IFSelect OCP.IGESAppli OCP.IGESBasic OCP.IGESCAFControl OCP.IGESControl
    OCP.IGESConvGeom OCP.IGESData OCP.IGESDefs OCP.IGESDimen OCP.IGESDraw OCP.IGESFile OCP.IGESGeom
    OCP.IGESGraph OCP.IGESSelect OCP.IGESSolid OCP.IGESToBRep OCP.IMeshData OCP.IMeshTools OCP.Image
    OCP.IntAna OCP.IntAna2d OCP.IntCurve OCP.IntCurveSurface OCP.IntCurvesFace OCP.IntImp OCP.IntImpParGen
    OCP.IntPatch OCP.IntPolyh OCP.IntRes2d OCP.IntStart OCP.IntSurf OCP.IntTools OCP.Interface
    OCP.InterfaceGraphic OCP.Intf OCP.Intrv OCP.LDOM OCP.LProp OCP.LProp3d OCP.Law OCP.LocOpe
    OCP.LocalAnalysis OCP.MAT OCP.MAT2d OCP.MMgt OCP.MeshVS OCP.Message OCP.NCollection OCP.NIS OCP.NLPlate
    OCP.OSD OCP.OpenGl OCP.PCDM OCP.PLib OCP.Plate OCP.Plugin OCP.Poly OCP.Precision OCP.ProjLib OCP.Prs3d
    OCP.PrsMgr OCP.Quantity OCP.RWGltf OCP.RWMesh OCP.RWStepAP203 OCP.RWStepAP214 OCP.RWStepAP242
    OCP.RWStepBasic OCP.RWStepDimTol OCP.RWStepElement OCP.RWStepFEA OCP.RWStepGeom OCP.RWStepRepr
    OCP.RWStepShape OCP.RWStepVisual OCP.RWStl OCP.Resource OCP.STEPCAFControl OCP.STEPConstruct
    OCP.STEPControl OCP.STEPEdit OCP.STEPSelections OCP.Select3D OCP.SelectBasics OCP.SelectMgr
    OCP.ShapeAlgo OCP.ShapeAnalysis OCP.ShapeBuild OCP.ShapeConstruct OCP.ShapeCustom OCP.ShapeExtend
    OCP.ShapeFix OCP.ShapeProcess OCP.ShapeProcessAPI OCP.ShapeUpgrade OCP.Standard OCP.StdDrivers
    OCP.StdFail OCP.StdLDrivers OCP.StdLPersistent OCP.StdObjMgt OCP.StdObject OCP.StdPersistent OCP.StdPrs
    OCP.StdSelect OCP.StdStorage OCP.StepAP203 OCP.StepAP209 OCP.StepAP214 OCP.StepAP242 OCP.StepBasic
    OCP.StepData OCP.StepDimTol OCP.StepElement OCP.StepFEA OCP.StepGeom OCP.StepRepr OCP.StepShape
    OCP.StepToGeom OCP.StepToTopoDS OCP.StepVisual OCP.StlAPI OCP.Storage OCP.Sweep OCP.TColGeom
    OCP.TColGeom2d OCP.TColStd OCP.TColgp OCP.TCollection OCP.TDF OCP.TDataStd OCP.TDataXtd OCP.TDocStd
    OCP.TFunction OCP.TNaming OCP.TObj OCP.TPrsStd OCP.TShort OCP.TopAbs OCP.TopBas OCP.TopClass OCP.TopCnx
    OCP.TopExp OCP.TopLoc OCP.TopOpeBRep OCP.TopOpeBRepBuild OCP.TopOpeBRepDS OCP.TopOpeBRepTool
    OCP.TopTools OCP.TopTrans OCP.TopoDS OCP.TopoDSToStep OCP.Transfer OCP.UTL OCP.Units OCP.UnitsAPI
    OCP.UnitsMethods OCP.V3d OCP.Voxel OCP.Vrml OCP.VrmlAPI OCP.XBRepMesh OCP.XCAFApp OCP.XCAFDimTolObjects
    OCP.XCAFDoc OCP.XCAFNoteObjects OCP.XCAFPrs OCP.XCAFView OCP.XSControl OCP.XmlDrivers OCP.XmlLDrivers
    OCP.XmlMDF OCP.XmlMDataStd OCP.XmlMDataXtd OCP.XmlMDocStd OCP.XmlMFunction OCP.XmlMNaming OCP.XmlObjMgt
    OCP.XmlTObjDrivers OCP.XmlXCAFDrivers OCP.Xw OCP OCP.collections OCP.gce OCP.gp OCP.math
""".split())
_OBS_NATIVE_NESTED_HOLD071 = tuple("""
    OCP.Geom.GeomEval_RepCurveDesc OCP.Geom.GeomEval_RepSurfaceDesc OCP.Geom2d.Geom2dEval_RepCurveDesc
    OCP.Geom2dAdaptor.Geom2dEval_RepCurveDesc OCP.GeomAdaptor.GeomEval_RepCurveDesc
    OCP.GeomAdaptor.GeomEval_RepSurfaceDesc OCP.GeomLProp.LProp_SurfaceUtils OCP.LProp.LProp_CurveUtils
    OCP.NCollection.NCollection_MapAlgo OCP.NCollection.NCollection_PackedMapAlgo
    OCP.NCollection.NCollection_Primes OCP.OpenGl.OpenGl_Raytrace OCP.Standard.occ OCP.TopoDS.TopoDS
""".split())
_OBS_NATIVE_WRAPPER_PIN_SHA071 = "10ee5b69448031a32cc597b04cb86c056f9282da590e0f7b4572bd2b05b84668"


def _obs_native_origin_path071(path, site, label):
    """Ordinary canonical private file with no symlink component."""
    import stat as _obs_native_stat
    path = Path(path)
    if (not path.is_absolute() or ".." in path.parts or path.resolve() != path or
            not path.is_relative_to(site)):
        raise ValueError("Observer " + label + " path/origin escapes private runtime")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        if current.is_symlink():
            raise ValueError("Observer " + label + " source/path contains a symlink")
    if not path.is_file() or not _obs_native_stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Observer " + label + " source file is absent/nonregular")
    return path


def _obs_native_import_spec071(spec, name, path, package, extension, label):
    from importlib.machinery import SourceFileLoader, ExtensionFileLoader
    expected_loader = ExtensionFileLoader if extension else SourceFileLoader
    if spec is None or getattr(spec, "name", None) != name:
        raise ValueError("Observer " + label + " spec name changed: " + name[:160])
    if getattr(spec, "has_location", None) is not True:
        raise ValueError("Observer " + label + " spec location/loader changed: " + name[:160])
    if getattr(spec, "origin", None) is None or Path(spec.origin) != path:
        raise ValueError("Observer " + label + " origin changed: " + name[:160])
    loader = getattr(spec, "loader", None)
    if (type(loader) is not expected_loader or getattr(loader, "name", None) != name or
            Path(getattr(loader, "path", "")) != path):
        raise ValueError("Observer " + label + " loader changed: " + name[:160])
    locations = getattr(spec, "submodule_search_locations", None)
    if package:
        if locations is None or [Path(p) for p in locations] != [path.parent]:
            raise ValueError("Observer " + label + " package spec path changed: " + name[:160])
    elif locations is not None:
        raise ValueError("Observer " + label + " nonpackage spec changed: " + name[:160])


def _obs_native_import_module071(module, name, path, package, extension):
    from types import ModuleType
    if type(module) is not ModuleType or getattr(module, "__name__", None) != name:
        raise ValueError("Observer loaded module name changed: " + name[:160])
    spec = getattr(module, "__spec__", None)
    _obs_native_import_spec071(spec, name, path, package, extension, "loaded")
    if Path(getattr(module, "__file__", "")) != path:
        raise ValueError("Observer preloaded module is not the pinned runtime module origin: " + name[:160])
    if getattr(module, "__loader__", None) is not spec.loader:
        raise ValueError("Observer loaded module loader differs from its spec: " + name[:160])
    if getattr(module, "__package__", None) != (name if package else name.rpartition(".")[0]):
        raise ValueError("Observer loaded module package changed: " + name[:160])
    if package and [Path(p) for p in getattr(module, "__path__", ())] != [path.parent]:
        raise ValueError("Observer preloaded package search path changed: " + name[:160])


def _obs_native_wrapper_ownership071(site, recipes, extension_path):
    """Count real installed RECORD rows without owner/row deduplication."""
    sources = {path: (name, raw) for name, (path, raw) in recipes.items()}
    wanted = {**sources, extension_path: ("OCP.OCP", None)}
    owners = {path: [] for path in wanted}
    native_distributions = 0
    for distribution in metadata.distributions(path=[str(site)]):
        base = Path(distribution.locate_file("")).resolve()
        if base != site:
            raise ValueError("Observer RECORD ownership distribution is outside private site")
        distribution_name = distribution.metadata.get("Name", "")
        if type(distribution_name) is not str or not distribution_name:
            raise ValueError("Observer RECORD ownership distribution has no name")
        normalized = re.sub(r"[-_.]+", "-", distribution_name).lower()
        if normalized == "cadquery-ocp-novtk":
            native_distributions += 1
        rows = distribution.files
        if rows is None:
            raise ValueError("Observer RECORD ownership data is missing")
        for row in rows:
            located = Path(distribution.locate_file(row)).resolve()
            if located in owners:
                owners[located].append((distribution, normalized, row))
    if native_distributions != 1:
        raise ValueError("Observer RECORD ownership has missing/duplicate native distributions")
    for path, entries in owners.items():
        if len(entries) != 1:
            raise ValueError("Observer RECORD ownership missing/duplicate row or owner: " + wanted[path][0][:160])
        distribution, normalized, row = entries[0]
        if normalized != "cadquery-ocp-novtk" or distribution.version != "8.0.1.1.0":
            raise ValueError("Observer RECORD ownership/version changed: " + wanted[path][0][:160])
        if str(row) != path.relative_to(site).as_posix():
            raise ValueError("Observer RECORD ownership path is an alternate source alias")
        row_hash = getattr(row, "hash", None)
        row_size = getattr(row, "size", None)
        if (row_hash is None or getattr(row_hash, "mode", None) != "sha256" or
                type(getattr(row_hash, "value", None)) is not str or
                type(row_size) is not int or row_size != path.stat().st_size):
            raise ValueError("Observer RECORD ownership hash/size is incomplete or changed: " + wanted[path][0][:160])
        digest_text = row_hash.value
        if re.fullmatch(r"[A-Za-z0-9_-]{43}", digest_text) is None:
            raise ValueError("Observer RECORD ownership SHA256 is malformed")
        try:
            digest = base64.urlsafe_b64decode(digest_text + "=")
        except (ValueError, TypeError) as exc:
            raise ValueError("Observer RECORD ownership SHA256 is invalid") from exc
        if len(digest) != 32 or base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=") != digest_text:
            raise ValueError("Observer RECORD ownership SHA256 is not canonical")
        raw = wanted[path][1]
        if raw is not None and (row_size != len(raw) or digest != hashlib.sha256(raw).digest()):
            raise ValueError("Observer wrapper source RECORD ownership hash/size changed: " + wanted[path][0][:160])


def _obs_native_wrapper_exports071(name, module, target, extension, graph, wrappers):
    """Validate exact wildcard identities after all public children classify."""
    target_values = vars(target)
    if "__all__" in target_values:
        exports = target_values["__all__"]
        if (type(exports) not in (list, tuple) or len(exports) > len(target_values) or
                any(type(key) is not str or not key or key not in target_values for key in exports) or
                len(set(exports)) != len(exports)):
            raise ValueError("Observer canonical wildcard export list is invalid: " + name[:160])
        exports = tuple(exports)
    else:
        exports = tuple(key for key in target_values if not key.startswith("_"))
    values = vars(module)
    allowed_public = {key for key in exports if not key.startswith("_")}
    if name == "OCP":
        if values.get("OCP") is not extension:
            raise ValueError("Observer root canonical extension child attachment changed")
        if "OCP" in exports and target_values["OCP"] is not extension:
            raise ValueError("Observer canonical export conflicts with extension child")
        allowed_public.add("OCP")
        if "__version__" not in target_values or values.get("__version__") is not target_values["__version__"]:
            raise ValueError("Observer root explicit version export identity changed")
        # Import machinery may attach a checked public child even when the
        # parent's canonical __all__ did not wildcard-export that name.
        for child, child_module in graph.items():
            if child in _OBS_NATIVE_PUBLIC071 and child.count(".") == 1:
                key = child[len("OCP."):]
                canonical_child = getattr(extension, key, None)
                if (values.get(key) is not child_module or canonical_child is None or
                        not (child_module is canonical_child or wrappers.get(child) is canonical_child)):
                    raise ValueError("Observer root public child export attachment changed: " + child[:160])
                allowed_public.add(key)
    for key in exports:
        if key not in values:
            raise ValueError("Observer wrapper export is missing: " + name[:120] + "." + key[:120])
        expected = target_values[key]
        if values[key] is expected:
            continue
        # Only the authenticated immediate public child may replace its
        # corresponding canonical namespace on the actual public parent.
        child = name + "." + key
        if (name == "OCP" and child in wrappers and graph.get(child) is values[key] and
                wrappers[child] is expected):
            continue
        raise ValueError("Observer wrapper export/child identity changed: " + name[:120] + "." + key[:120])
    if {key for key in values if not key.startswith("_")} != allowed_public:
        raise ValueError("Observer wrapper has extra public exports: " + name[:160])


def _obs_native_origins(expected_paths, site, native=None):
    """Verify finite source/ownership/origins and loaded graphs; import no native."""
    import sys as _obs_native_sys
    import stat as _obs_native_stat
    from importlib.machinery import PathFinder as _obs_native_path_finder
    from importlib.util import find_spec as _obs_native_find_spec, resolve_name as _obs_native_resolve_name
    site = Path(site)
    if not site.is_absolute() or site.resolve() != site or not site.is_dir():
        raise ValueError("Observer private site package path is not canonical")
    current = Path(site.anchor)
    for part in site.parts[1:]:
        current = current / part
        if current.is_symlink():
            raise ValueError("Observer private package path contains a symlink")
    expected_paths = {k: Path(v) for k, v in expected_paths.items()}
    if (not {"OCP.OCP", "build123d.persistence"}.issubset(expected_paths) or
            not set(expected_paths).issubset({"OCP", "OCP.OCP", "build123d.persistence"})):
        raise ValueError("Observer fixed origin module domain changed")
    package_paths = {"OCP": site / "OCP/__init__.py", "build123d": site / "build123d/__init__.py"}
    if (expected_paths["build123d.persistence"] != site / "build123d/persistence.py" or
            ("OCP" in expected_paths and expected_paths["OCP"] != package_paths["OCP"])):
        raise ValueError("Observer fixed runtime origin path changed")
    extension_path = expected_paths["OCP.OCP"]
    if (extension_path.parent != site / "OCP" or
            re.fullmatch(r"OCP(?:\.[A-Za-z0-9_-]+)*\.so", extension_path.name) is None):
        raise ValueError("Observer canonical extension origin path changed")
    _obs_native_origin_path071(extension_path, site, "canonical extension")
    graph = {name: module for name, module in tuple(_obs_native_sys.modules.items())
             if type(name) is str and (name == "OCP" or name.startswith("OCP."))}
    if any(len(name) > 256 for name in graph):
        raise ValueError("Observer OCP alias name exceeds bounded domain")
    recipes, manifest = {}, []
    for name in _OBS_NATIVE_PUBLIC071:
        raw = (b"from OCP.OCP import *\n\nfrom OCP.OCP import __version__\n" if name == "OCP" else
               ("from ..OCP." + name[len("OCP."):] + " import *\n").encode("ascii"))
        path = _obs_native_origin_path071(site / name.replace(".", "/") / "__init__.py", site, "wrapper source")
        # Exact bounded complete source read; no binary read or partial proof.
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as source:
            before = os.fstat(source.fileno())
            if not _obs_native_stat.S_ISREG(before.st_mode) or before.st_size != len(raw):
                raise ValueError("Observer wrapper source descriptor size/type changed: " + name[:160])
            actual = source.read(len(raw) + 1)
            after = os.fstat(source.fileno())
        if (before.st_size != len(raw) or after.st_size != len(raw) or actual != raw or
                not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns or
                before.st_ctime_ns != after.st_ctime_ns or
                hashlib.sha256(actual).digest() != hashlib.sha256(raw).digest()):
            raise ValueError("Observer wrapper source bytes/hash changed: " + name[:160])
        fixed = _obs_native_path_finder.find_spec(name, list(_obs_native_sys.path) if name == "OCP" else [str(site / "OCP")])
        _obs_native_import_spec071(fixed, name, path, True, False, "fixed wrapper")
        recipes[name] = (path, raw)
        manifest.append({"path": path.relative_to(site).as_posix(), "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()})
    manifest.sort(key=lambda row: row["path"])
    manifest_raw = json.dumps(manifest, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if (len(manifest) != 318 or sum(row["bytes"] for row in manifest) != 9395 or
            hashlib.sha256(manifest_raw).hexdigest() != _OBS_NATIVE_WRAPPER_PIN_SHA071):
        raise ValueError("Observer finite wrapper source FilePin domain changed")
    _obs_native_wrapper_ownership071(site, recipes, extension_path)
    all_paths = {**package_paths, **expected_paths}
    for name, path in all_paths.items():
        _obs_native_origin_path071(path, site, "import origin")
        search = list(_obs_native_sys.path) if "." not in name else [str(site / name.rsplit(".", 1)[0].replace(".", "/"))]
        package, is_extension = name in package_paths, name == "OCP.OCP"
        fixed = _obs_native_path_finder.find_spec(name, search)
        _obs_native_import_spec071(fixed, name, path, package, is_extension, "fixed")
        # Never ask util.find_spec to import an absent native parent.
        if "." not in name or name.rsplit(".", 1)[0] in _obs_native_sys.modules:
            selected = _obs_native_find_spec(name)
            _obs_native_import_spec071(selected, name, path, package, is_extension, "active")
        module = _obs_native_sys.modules.get(name)
        if module is not None:
            _obs_native_import_module071(module, name, path, package, is_extension)
    extension = graph.get("OCP.OCP")
    wrappers = {}
    if graph:
        if extension is None or graph.get("OCP") is None:
            raise ValueError("Observer canonical extension/public parent is missing")
        wrappers["OCP"] = extension
        for name, module in graph.items():
            if name in ("OCP", "OCP.OCP"):
                continue
            suffix = name[len("OCP."):]
            if suffix.startswith("OCP."):
                suffix = suffix[len("OCP."):]
            expected = extension
            for part in suffix.split("."):
                expected = getattr(expected, part, None)
            # Preserve the exact canonical-container route, including nested
            # compiled namespaces without Python wrapper metadata.
            if expected is not None and module is expected:
                continue
            if name in _OBS_NATIVE_NESTED_HOLD071:
                try:
                    resolved = _obs_native_resolve_name("..OCP." + name[len("OCP."):], getattr(module, "__package__", ""))
                except (ValueError, TypeError, ImportError):
                    resolved = "<unresolved>"
                raise ValueError("Observer nested wrapper relative target is unsupported: " + name[:100] + " -> " + resolved[:100])
            if name not in recipes or name.count(".") != 1 or expected is None:
                raise ValueError("Observer unexplained OCP alias outside canonical extension: " + name[:160])
            path = recipes[name][0]
            _obs_native_import_module071(module, name, path, True, False)
            active = _obs_native_find_spec(name)  # its public parent is loaded
            _obs_native_import_spec071(active, name, path, True, False, "active wrapper")
            target = _obs_native_resolve_name("..OCP." + suffix, module.__package__)
            if target != "OCP.OCP." + suffix:
                raise ValueError("Observer wrapper relative import target changed: " + name[:160])
            wrappers[name] = expected
        # Classify first, compare all wildcard identities second: the root may
        # contain independently authenticated public-child package attachments.
        for name, target in wrappers.items():
            _obs_native_wrapper_exports071(name, graph[name], target, extension, graph, wrappers)
    for name, module in tuple(_obs_native_sys.modules.items()):
        if type(name) is str and name.startswith("build123d."):
            path = getattr(module, "__file__", None)
            origin = getattr(getattr(module, "__spec__", None), "origin", None)
            distribution = metadata.distribution("build123d")
            if (not path or not origin or Path(path) != Path(origin) or
                    not Path(path).is_relative_to(site / "build123d") or
                    Path(path).relative_to(site) not in [Path(p) for p in distribution.files or ()]):
                raise ValueError("Observer preloaded build123d module origin/ownership changed: " + name[:160])
            _obs_native_origin_path071(path, site, "build123d module")
    if native is not None:
        for name, binding in native.items():
            if not callable(binding):
                continue
            declared_module = getattr(binding, "__module__", "")
            if not (declared_module == "build123d.persistence" or declared_module.startswith("OCP.OCP.")):
                raise ValueError("Observer imported binding declares an unreviewed module: " + str(name)[:160])
            module = _obs_native_sys.modules.get(declared_module)
            if module is None or getattr(module, getattr(binding, "__name__", ""), None) is not binding:
                raise ValueError("Observer imported binding differs from actual checked module: " + str(name)[:160])
    current_graph = {name: module for name, module in tuple(_obs_native_sys.modules.items())
                     if type(name) is str and (name == "OCP" or name.startswith("OCP."))}
    if set(current_graph) != set(graph) or any(current_graph[name] is not module for name, module in graph.items()):
        raise ValueError("Observer native module graph changed during import validation")


def load_comparison_observer(closure_path, *, store, mode, observer_scope,
                             producer_receipt, case_plan=None):
    """Load fixed qualification sources after the independently pinned outer gate.

    Target material coverage/rules have no adopted source roster and remain held.
    The producer SHA environment is supplied by the authenticated guarded runner;
    digest text inside the receipt is never its own source of authority.
    """
    if type(mode) is not str or mode not in ("qualification", "target"):
        raise ValueError("Observer mode must be qualification or target")
    if mode == "qualification" and case_plan is not None:
        raise ValueError("Qualification case_plan must be None")
    if mode == "target":
        raise ValueError("Target qualification requires authenticated real-source scope and coverage rules")
    fixed_scope = "configs/mechanical-r2/pv071-observer-qualification-scope.json"
    if Path(observer_scope).resolve() != (_ROOT / fixed_scope).resolve():
        raise ValueError("Qualification observer scope path changed")
    raw = _obs_native_file(observer_scope)
    if _obs_native_sha(raw) != "0da5bcebd1ab790273b3e9a387f4fa0d84491ea7d2b351ab76cb38249c585dc0":
        raise ValueError("Qualification observer scope source changed")
    scope = _closure_json(raw)
    if (scope["mode"] != mode or scope["target_case_credit"] is not False or
            scope["case_plan_sha256"] is not None or scope["case_id"] != "C03"):
        raise ValueError("Qualification scope authority mismatch")
    validate_closure(closure_path)
    for pin in [scope["fixture_recipe"], *scope["source_inputs"].values()]:
        _obs_native_pin(pin)
    receipt_raw = _obs_native_file(producer_receipt)
    expected_receipt = os.environ.get("PV071_OBSERVER_PRODUCER_SHA256")
    named_receipt = os.environ.get("PV071_OBSERVER_PRODUCER_RECEIPT")
    if (type(expected_receipt) is not str or not re.fullmatch(r"[0-9a-f]{64}", expected_receipt) or
            expected_receipt != _obs_native_sha(receipt_raw) or not named_receipt or
            Path(named_receipt).resolve() != Path(producer_receipt).resolve()):
        raise ValueError("Observer producer receipt lacks independently pinned outer authentication")
    producer = _closure_json(receipt_raw)
    _obs_native_closed(producer, (
        "schema_version", "record_kind", "repository", "producer_commit", "producer_tree",
        "execution_commit", "execution_tree", "scope_ref", "fixture_recipe_ref", "closure_ref",
        "source_files", "runtime_binding_map", "source_verification_ref", "resource_policy_ref",
        "admission_receipt_ref", "run_id", "run_attempt", "job_id", "evidence_role",
        "target_case_credit"), "ProducerReceipt")
    if (type(producer["schema_version"]) is not int or producer["schema_version"] != 1 or
            producer["record_kind"] != "pv071-observer-producer-receipt" or
            producer["repository"] != "pwdel/autonomous-crawler-lab" or
            producer["evidence_role"] != "observer-qualification" or
            producer["target_case_credit"] is not False or
            type(producer["run_attempt"]) is not int or producer["run_attempt"] != 1 or
            any(type(producer[k]) is not str or not re.fullmatch(r"[1-9][0-9]{0,63}", producer[k])
                for k in ("run_id", "job_id")) or
            any(type(producer[k]) is not str or not re.fullmatch(r"[0-9a-f]{40}", producer[k])
                for k in ("producer_commit", "producer_tree", "execution_commit", "execution_tree"))):
        raise ValueError("Invalid observer producer authority")
    scope_pin = {"path": fixed_scope, "bytes": len(raw), "sha256": _obs_native_sha(raw)}
    if (producer["scope_ref"] != scope_pin or
            producer["fixture_recipe_ref"] != scope["fixture_recipe"] or
            producer["closure_ref"] != scope["source_inputs"]["closure"]):
        raise ValueError("Observer producer source binding mismatch")
    files = producer["source_files"]
    if type(files) is not list or not 8 <= len(files) <= 32:
        raise ValueError("Observer producer source roster invalid")
    names = [p.get("path") if type(p) is dict else None for p in files]
    if any(type(x) is not str for x in names) or names != sorted(set(names)):
        raise ValueError("Observer producer source roster is not unique/sorted")
    required = {fixed_scope, "experiments/mechanical_r2_pv_fork_mount_native_071.py",
                scope["fixture_recipe"]["path"], _EXPECTED["runtime"]["lock"]["path"],
                *(p["path"] for p in scope["source_inputs"].values())}
    if not required <= set(names) or len(set(names) - required) < 1:
        raise ValueError("Observer source roster omits helper or guarded launch source")
    for pin in files:
        _obs_native_pin(pin)
    external_reports = {name: _closure_json(_obs_native_pin(producer[name], repository=False))
                        for name in ("source_verification_ref", "admission_receipt_ref")}
    policy = _closure_json(_obs_native_pin(producer["resource_policy_ref"]))
    if (producer["resource_policy_ref"]["path"] != "configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json" or
            producer["resource_policy_ref"]["sha256"] != "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a"):
        raise ValueError("Observer fixed native070 resource policy changed")
    binding = producer["runtime_binding_map"]
    _obs_native_closed(binding, ("build123d", "cadquery_ocp_novtk", "lock_ref", "parser",
        "serializer", "python", "runtime_sources", "new_feature_bindings_ref"), "BindingMap")
    if any(binding[k] != v for k, v in {
            "build123d": "0.13.0", "cadquery_ocp_novtk": "8.0.1.1.0", "python": "3.11.15",
            "parser": "build123d.persistence.deserialize_shape",
            "serializer": "build123d.persistence.serialize_shape"}.items()):
        raise ValueError("Observer runtime binding version/API changed")
    _obs_native_pin(binding["lock_ref"])
    _obs_native_pin(binding["new_feature_bindings_ref"])
    if (binding["new_feature_bindings_ref"]["bytes"] != 19981 or
            binding["new_feature_bindings_ref"]["sha256"] != "1c7896989a5eb8e34a18e9d23f5ace4d48d9ba940e6ebbea1b24b40f119b0c5e"):
        raise ValueError("Observer boundary binding declaration map changed")
    if binding["lock_ref"]["sha256"] != _EXPECTED["runtime"]["lock"]["sha256"]:
        raise ValueError("Observer binding lock mismatch")
    sources = binding["runtime_sources"]
    if type(sources) is not list or len(sources) != 3:
        raise ValueError("Observer runtime source map missing")
    trusted_site = _obs_native_outer_context(producer, producer_receipt,
        external_reports["source_verification_ref"], external_reports["admission_receipt_ref"], policy)
    seen, runtime_paths = [], {}
    for source in sources:
        _obs_native_closed(source, ("bytes", "distribution", "module", "relative_path", "sha256", "version"), "RuntimeSource")
        expected_distribution = "build123d" if source["module"] == "build123d.persistence" else "cadquery-ocp-novtk"
        if source["distribution"] != expected_distribution:
            raise ValueError("Observer runtime source distribution not reviewed")
        if source["module"] not in ("build123d.persistence", "OCP", "OCP.OCP"):
            raise ValueError("Observer runtime source module not reviewed")
        relative = Path(source["relative_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Observer runtime source path invalid")
        permitted_path = (str(relative) == "build123d/persistence.py" if source["module"] == "build123d.persistence" else
                          str(relative) == "OCP/__init__.py" if source["module"] == "OCP" else
                          re.fullmatch(r"OCP/OCP(?:\.[A-Za-z0-9_-]+)*\.so", str(relative)) is not None)
        if not permitted_path:
            raise ValueError("Observer runtime source path/module mismatch")
        distribution = metadata.distribution(source["distribution"])
        if Path(distribution.locate_file("")).resolve() != trusted_site:
            raise ValueError("Observer distribution is outside actual guarded private site-packages")
        if source["version"] != distribution.version or source["version"] != _lock()[source["distribution"]]:
            raise ValueError("Observer runtime source version changed")
        if (type(source["bytes"]) is not int or source["bytes"] <= 0 or
                type(source["sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", source["sha256"]) or
                distribution.files is None or relative not in [Path(x) for x in distribution.files]):
            raise ValueError("Observer runtime source is outside actual installed distribution roster")
        if source["module"] == "OCP.OCP":
            extensions = [Path(p) for p in distribution.files
                          if re.fullmatch(r"OCP/OCP(?:\.[A-Za-z0-9_-]+)*\.so", str(p))]
            if extensions != [relative]:
                raise ValueError("Observer installed OCP extension ownership is not unique")
        runtime_path = Path(distribution.locate_file(relative))
        if runtime_path.is_symlink() or not runtime_path.is_file() or runtime_path.stat().st_size != source["bytes"]:
            raise ValueError("Observer runtime source size changed")
        digest, actual_bytes = hashlib.sha256(), 0
        with runtime_path.open("rb") as runtime_stream:
            for chunk in iter(lambda: runtime_stream.read(1048576), b""):
                actual_bytes += len(chunk)
                if actual_bytes > source["bytes"]:
                    raise ValueError("Observer runtime source grew while hashing")
                digest.update(chunk)
        if actual_bytes != source["bytes"] or digest.hexdigest() != source["sha256"]:
            raise ValueError("Observer actual installed runtime source changed")
        seen.append((source["module"], source["relative_path"]))
        runtime_paths[source["module"]] = runtime_path
    if seen != sorted(set(seen)) or {"build123d.persistence", "OCP", "OCP.OCP"} != {x[0] for x in seen}:
        raise ValueError("Observer runtime parser/extension source map incomplete")
    ownership = {source["relative_path"]: [] for source in sources}
    for installed in metadata.distributions(path=[str(trusted_site)]):
        owned = {str(p) for p in installed.files or ()}
        name = re.sub(r"[-_.]+", "-", installed.metadata.get("Name", "")).lower()
        for relative in ownership:
            if relative in owned:
                ownership[relative].append(name)
    if any(ownership[source["relative_path"]] != [source["distribution"]] for source in sources):
        raise ValueError("Observer runtime source has missing/duplicate/substituted RECORD ownership")
    # Authenticate the real EvidenceStore class source without executing another
    # helper or importing an arbitrary caller-selected module.
    expected_store = scope["source_inputs"]["evidence_store"]
    store_class = type(store)
    init = getattr(store_class, "__init__", None)
    globals_map = getattr(init, "__globals__", {})
    expected_path = (_ROOT / expected_store["path"]).resolve()
    if (store_class.__name__ != "EvidenceStore" or globals_map.get("EvidenceStore") is not store_class or
            "__file__" not in globals_map or Path(globals_map["__file__"]).resolve() != expected_path or
            not hasattr(init, "__code__") or Path(init.__code__.co_filename).resolve() != expected_path or
            any(not callable(getattr(store, name, None)) for name in
                ("read_blob", "retain_blob", "begin_operation", "commit_operation", "require_committed",
                 "append_summary", "audit"))):
        raise ValueError("Observer requires actual fixed-source EvidenceStore")
    _obs_native_store_ready(store)
    _obs_native_origins(runtime_paths, trusted_site)
    kernel = load_native(closure_path)
    native = dict(kernel._b)
    native.update(_obs_native_imports())
    _obs_native_origins(runtime_paths, trusted_site, native)
    _obs_native_store_ready(store)
    return _ComparisonObserver071(store, scope, _obs_native_sha(raw), producer, receipt_raw, native, kernel)


class _ComparisonObserver071:
    """One owning binary operation at a time; immutable retained references."""

    def __init__(self, store, scope, scope_sha, producer, producer_raw, native, kernel):
        self._store, self._scope, self._scope_sha = store, deepcopy(scope), scope_sha
        self._producer, self._b, self._kernel = deepcopy(producer), native, kernel
        self._operands, self._observations, self._measurements, self._summaries = {}, {}, {}, {}
        self._failed = False
        self._producer_ref = store.retain_blob("C03", "descriptor", producer_raw)
        source_raw = _canonical(scope)
        self._context_ref = store.retain_blob("C03", "descriptor", source_raw,
                                               links=[self._producer_ref])

    def _base(self, kind):
        return {"schema_version": 1, "record_kind": kind, "mode": "qualification",
                "evidence_role": "observer-qualification", "target_case_credit": False,
                "case_id": "C03"}

    def _source(self, table, key):
        value = self._scope[table][key]
        return {"scope_path": "configs/mechanical-r2/pv071-observer-qualification-scope.json",
                "table": table, "record_id": key, "subrecord_sha256": _obs_native_sha(_canonical(value))}

    def _source_resolve(self, ref):
        _obs_native_closed(ref, ("scope_path", "table", "record_id", "subrecord_sha256"), "SourceRecordRef")
        if ref["table"] not in ("operands", "queries", "proof_specs", "recipes", "frames", "groups"):
            raise ValueError("Unknown observer source table")
        if ref["record_id"] not in self._scope[ref["table"]] or self._source(ref["table"], ref["record_id"]) != ref:
            raise ValueError("Observer source record binding mismatch")
        return self._scope[ref["table"]][ref["record_id"]]

    def _children(self, shape):
        iterator = self._b["TopoDS_Iterator"](shape, True, True)
        result = []
        while iterator.More():
            result.append(iterator.Value())
            iterator.Next()
        return result

    def _nodes(self, shape):
        result = list(self._kernel._walk(shape))
        if len(result) > 192:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: topology occurrence count")
        return result

    def _unique(self, nodes, kind):
        result = []
        for shape in nodes:
            if shape.ShapeType().name == "TopAbs_" + kind and not any(shape.IsSame(x) for x in result):
                result.append(shape)
        return result

    def _xyz(self, point):
        values = [float(point.X()), float(point.Y()), float(point.Z())]
        if not all(math.isfinite(x) for x in values):
            raise ValueError("Nonfinite actual native coordinate")
        return values

    def _matrix(self, transform):
        value = [[float(transform.Value(i, j)) for j in (1, 2, 3, 4)] for i in (1, 2, 3)]
        if not all(math.isfinite(x) for row in value for x in row):
            raise ValueError("Nonfinite native transform")
        return value

    def _props(self, shape, dimension):
        props = self._b["GProp_GProps"]()
        name = {3: "VolumeProperties_s", 2: "SurfaceProperties_s", 1: "LinearProperties_s"}[dimension]
        getattr(self._b["BRepGProp"], name)(shape, props)
        mass = float(props.Mass())
        centre = self._xyz(props.CentreOfMass())
        matrix = props.MatrixOfInertia()
        inertia = [[float(matrix.Value(i, j)) for j in (1, 2, 3)] for i in (1, 2, 3)]
        if not math.isfinite(mass) or mass < 0 or not all(math.isfinite(x) for row in inertia for x in row):
            raise ValueError("Invalid signed native properties")
        return mass, centre, inertia

    def _measure(self, shape, raw_ref):
        if shape is None or shape.IsNull():
            raise ValueError("Missing or null native shape is never zero material")
        raw = self._b["serialize_shape"](shape)
        if type(raw) is not bytes or not raw or len(raw) > 65536:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: complete native BREP")
        nodes = self._nodes(shape)
        occurrences = self._kernel._topology(shape)
        kinds = ("COMPOUND", "COMPSOLID", "SOLID", "SHELL", "FACE", "WIRE", "EDGE", "VERTEX", "SHAPE")
        unique = {k: self._unique(nodes, k) for k in kinds}
        counts = {"TopAbs_" + k: len(unique[k]) for k in kinds}
        valid = self._b["BRepCheck_Analyzer"](shape).IsValid()
        if type(valid) is not bool or not valid:
            raise ValueError("Invalid native shape")
        solids, components = unique["SOLID"], []
        solid_occurrences = sum(node.ShapeType().name == "TopAbs_SOLID" for node in nodes)
        if solid_occurrences != len(solids):
            raise ValueError("Repeated native SOLID occurrences collapse under IsSame; material multiplicity is unqualified")
        reasons = {"bounds": None, "com": None, "inertia": None, "area": None, "length": None}
        volume, area, length, com, inertia, units = None, None, None, None, None, None
        if solids:
            volume, com, inertia = self._props(shape, 3)
            if volume <= 0:
                raise ValueError("Degenerate or negatively oriented solid material")
            for solid in solids:
                mass, centre, tensor = self._props(solid, 3)
                if mass <= 0 or not self._b["BRepCheck_Analyzer"](solid).IsValid():
                    raise ValueError("Degenerate or invalid native solid component")
                box = self._b["Bnd_Box"]()
                self._b["BRepBndLib"].Add_s(solid, box, False)
                if box.IsVoid():
                    raise ValueError("Solid component bounds unavailable")
                bounds = list(map(float, box.Get()))
                if len(bounds) != 6 or not all(math.isfinite(x) for x in bounds):
                    raise ValueError("Nonfinite component bounds")
                components.append({"occurrence_index": next(i for i, n in enumerate(nodes) if n.IsSame(solid)),
                                   "orientation": str(solid.Orientation()), "signed_volume_mm3": mass,
                                   "bounds_mm": [bounds[:3], bounds[3:]], "com_mm": centre,
                                   "central_inertia": tensor})
            component_mass = math.fsum(item["signed_volume_mm3"] for item in components)
            if not math.isfinite(component_mass) or component_mass <= 0:
                raise ValueError("Actual solid-component mass sum is nonfinite or nonpositive")
            # This only bounds binary64 addition/grouping consistency; it is not
            # a geometric tolerance and never changes the material threshold.
            mass_roundoff = math.ulp(volume) + math.fsum(math.ulp(item["signed_volume_mm3"]) for item in components)
            if abs(volume - component_mass) > mass_roundoff:
                raise ValueError("Actual aggregate/component signed mass mismatch: aggregate=" + volume.hex() +
                                 " components=" + component_mass.hex() + " roundoff_bound=" + mass_roundoff.hex())
            # Actual disjoint conservative component enclosures are sufficient
            # for the scoped fragmented fixture. Unknown enclosure overlap holds.
            disjoint = all(any(a["bounds_mm"][1][k] < b["bounds_mm"][0][k] or
                               b["bounds_mm"][1][k] < a["bounds_mm"][0][k] for k in range(3))
                           for i, a in enumerate(components) for b in components[i + 1:])
            if not disjoint:
                raise ValueError("UNPROVEN_DISJOINTNESS: overlapping component enclosures")
            classification, dimension, units = "positive-3D", 3, "mm5"
            area = self._props(shape, 2)[0]
        elif not self._children(shape):
            if shape.ShapeType().name != "TopAbs_COMPOUND":
                raise ValueError("Only non-null valid childless compound is empty material")
            classification, dimension, volume = "valid-empty-material", -1, 0.0
            for k in reasons:
                reasons[k] = "empty material has no " + k + " property"
        else:
            classification, volume = "boundary-only", 0.0
            if unique["FACE"]:
                dimension, units = 2, "mm4"
                area, com, inertia = self._props(shape, 2)
                if area <= 0:
                    raise ValueError("Degenerate native boundary face")
            elif unique["EDGE"]:
                dimension, units = 1, "mm3"
                length, com, inertia = self._props(shape, 1)
                if length <= 0:
                    raise ValueError("Degenerate native boundary edge")
            elif unique["VERTEX"]:
                dimension = 0
                reasons["com"], reasons["inertia"] = "point-set has no mass centre", "point-set has no central inertia"
            else:
                raise ValueError("Unrecognized native boundary topology")
        bounds = None
        if dimension >= 0:
            box = self._b["Bnd_Box"]()
            self._b["BRepBndLib"].Add_s(shape, box, False)
            if box.IsVoid():
                raise ValueError("Nonempty native shape has void bounds")
            values = list(map(float, box.Get()))
            if len(values) != 6 or not all(math.isfinite(x) for x in values):
                raise ValueError("Nonfinite native enclosing bounds")
            bounds = [values[:3], values[3:]]
        if area is None and reasons["area"] is None:
            reasons["area"] = "no surface measure for this dimension"
        if length is None and reasons["length"] is None:
            reasons["length"] = "linear measure not applicable to selected material dimension"
        state = {"schema_version": 2, "record_kind": "pv071-native-shape-state",
                 "raw_brep_ref": raw_ref, "null": False, "valid": valid,
                 "shape_type": shape.ShapeType().name, "occurrences": _obs_native_topology_encode(occurrences),
                 "unique_topology_counts": counts, "classification": classification,
                 "effective_dimension": dimension, "signed_volume_mm3": volume,
                 "surface_area_mm2": area, "linear_length_mm": length,
                 "bounds_mm": bounds, "com_mm": com, "central_inertia": inertia,
                 "inertia_units": units, "solid_components": components, "undefined_reasons": reasons}
        if len(_canonical(state)) > 40960:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: native-state partition")
        if raw != self._b["serialize_shape"](shape) or occurrences != self._kernel._topology(shape):
            raise ValueError("Actual native observation changed its immutable shape")
        return state, raw, nodes

    def _same_number(self, actual, expected):
        # Equality in the native representation, allowing only a bounded floating
        # evaluation error. This is not a geometric tolerance or material EPS.
        expected = float(expected)
        return math.isfinite(actual) and abs(actual - expected) <= 8 * max(math.ulp(actual), math.ulp(expected))

    def _same_xyz(self, actual, expected):
        return len(actual) == len(expected) == 3 and all(self._same_number(a, e) for a, e in zip(actual, expected))

    def _boundary(self, shape, nodes, recipe_id):
        if recipe_id is None:
            return None
        recipe = self._scope["recipes"][recipe_id]
        frame = self._scope["frames"][recipe["frame_id"]]
        low, high = [[Fraction(x) for x in recipe[k]] for k in ("low_mm", "high_mm")]
        matrix = [[Fraction(x) for x in row] for row in frame["world_transform"]]
        unique = {k: self._unique(nodes, k) for k in ("SOLID", "SHELL", "FACE", "WIRE", "EDGE", "VERTEX")}
        if [len(unique[k]) for k in unique] != [1, 1, 6, 6, 12, 8]:
            raise ValueError("Whole-box native topology multiplicity mismatch")
        if sum(node.ShapeType().name == "TopAbs_SOLID" for node in nodes) != 1:
            raise ValueError("Scoped whole-box requires exactly one actual SOLID occurrence")
        solid, shell = unique["SOLID"][0], unique["SHELL"][0]
        if (not str(solid.Orientation()).endswith("TopAbs_FORWARD") or
                shell.Closed() is not True or not self._b["BRepCheck_Analyzer"](solid).IsValid()):
            raise ValueError("Whole-box valid forward solid/closed shell missing")
        vertices = unique["VERTEX"]
        coords = [self._xyz(self._b["BRep_Tool"].Pnt_s(self._b["TopoDS"].Vertex(v))) for v in vertices]
        expected = []
        for i in range(8):
            local = [high[k] if (i >> k) & 1 else low[k] for k in range(3)]
            expected.append([sum(row[k] * local[k] for k in range(3)) + row[3] for row in matrix])
        matched = []
        for point in coords:
            candidates = [i for i, corner in enumerate(expected) if self._same_xyz(point, corner)]
            if len(candidates) != 1:
                raise ValueError("Actual native box corner does not match source frame/dimensions")
            matched.extend(candidates)
        if len(set(matched)) != 8:
            raise ValueError("Native box corner connectivity duplicates")
        def native_id(node, kind):
            for i, actual in enumerate(unique[kind]):
                if node.IsSame(actual):
                    return i
            raise ValueError("Native incidence references unregistered topology")
        edge_rows, incidence = [], [[] for _ in range(12)]
        for edge in unique["EDGE"]:
            actual = self._b["TopoDS"].Edge(edge)
            adaptor = self._b["BRepAdaptor_Curve"](actual)
            if adaptor.GetType() != self._b["GeomAbs_CurveType"].GeomAbs_Line:
                raise ValueError("Whole-box edge is not an actual native line")
            first, last = float(adaptor.FirstParameter()), float(adaptor.LastParameter())
            if not math.isfinite(first) or not math.isfinite(last) or first >= last:
                raise ValueError("Whole-box finite native edge extents unavailable")
            endpoints = [self._xyz(adaptor.Value(t)) for t in (first, last)]
            children = self._children(edge)
            if len(children) != 2 or any(v.ShapeType().name != "TopAbs_VERTEX" for v in children):
                raise ValueError("Box edge lacks its two actual connected corners")
            ids = [native_id(v, "VERTEX") for v in children]
            if len(set(ids)) != 2 or not all(any(self._same_xyz(point, coords[v]) for v in ids) for point in endpoints):
                raise ValueError("Native line endpoints disagree with connected vertices")
            changed = [k for k in range(3) if not self._same_number(endpoints[0][k], endpoints[1][k])]
            # Source frames are exact signed permutations. Edges must connect
            # corners differing in exactly one local coordinate.
            local_a, local_b = matched[ids[0]], matched[ids[1]]
            if (local_a ^ local_b) not in (1, 2, 4) or len(changed) != 1:
                raise ValueError("Native edge is not one whole scoped box edge")
            line = adaptor.Line()
            direction, location = self._xyz(line.Direction()), self._xyz(line.Location())
            for point in endpoints:
                delta = [point[k] - location[k] for k in range(3)]
                cross = [delta[1] * direction[2] - delta[2] * direction[1],
                         delta[2] * direction[0] - delta[0] * direction[2],
                         delta[0] * direction[1] - delta[1] * direction[0]]
                if any(x != 0.0 for x in cross):
                    raise ValueError("Native supporting line/frame does not contain endpoint")
            edge_rows.append({"edge_id": native_id(edge, "EDGE"), "vertex_ids": ids,
                              "parameter_extent": [first, last], "endpoints_mm": endpoints,
                              "line_location_mm": location, "line_direction": direction,
                              "adaptor_transform": self._matrix(adaptor.Trsf())})
        face_rows, cycles = [], []
        for face in unique["FACE"]:
            face_id = native_id(face, "FACE")
            adaptor = self._b["BRepAdaptor_Surface"](self._b["TopoDS"].Face(face), True)
            if adaptor.GetType() != self._b["GeomAbs_SurfaceType"].GeomAbs_Plane:
                raise ValueError("Whole-box face is not an actual plane")
            plane = adaptor.Plane()
            normal, location = self._xyz(plane.Axis().Direction()), self._xyz(plane.Location())
            orientation = str(face.Orientation())
            if orientation.endswith("TopAbs_REVERSED"):
                normal = [-x for x in normal]
            elif not orientation.endswith("TopAbs_FORWARD"):
                raise ValueError("Unsupported native box face orientation")
            wires = self._children(face)
            if len(wires) != 1 or wires[0].ShapeType().name != "TopAbs_WIRE":
                raise ValueError("Whole-box face does not have one actual boundary wire")
            edges = self._children(wires[0])
            if len(edges) != 4 or len({native_id(e, "EDGE") for e in edges}) != 4:
                raise ValueError("Whole-box face is not bounded by four distinct edges")
            directed, corners = [], set()
            for edge in edges:
                eid = native_id(edge, "EDGE")
                vs = self._children(edge)
                if len(vs) != 2:
                    raise ValueError("Native oriented edge has wrong vertex incidence")
                forward = [v for v in vs if str(v.Orientation()).endswith("TopAbs_FORWARD")]
                reverse = [v for v in vs if str(v.Orientation()).endswith("TopAbs_REVERSED")]
                if len(forward) != 1 or len(reverse) != 1:
                    raise ValueError("Native boundary edge has inconsistent vertex orientation")
                pair = [native_id(forward[0], "VERTEX"), native_id(reverse[0], "VERTEX")]
                directed.append({"edge_id": eid, "from_vertex": pair[0], "to_vertex": pair[1],
                                 "orientation": str(edge.Orientation())})
                corners.update(pair)
                incidence[eid].append({"face_id": face_id, "orientation": str(edge.Orientation())})
            if len(corners) != 4:
                raise ValueError("Native planar face has wrong corner incidence")
            # Sort by actual connectivity without assuming iterator wire order.
            cycle = [directed.pop(0)]
            while directed:
                nxt = [e for e in directed if e["from_vertex"] == cycle[-1]["to_vertex"]]
                if len(nxt) != 1:
                    raise ValueError("Native face edges do not form an oriented closed cycle")
                cycle.append(nxt[0]); directed.remove(nxt[0])
            if cycle[-1]["to_vertex"] != cycle[0]["from_vertex"]:
                raise ValueError("Native face boundary cycle is open")
            local_indices = [matched[v] for v in corners]
            fixed = [k for k in range(3) if len({(i >> k) & 1 for i in local_indices}) == 1]
            if len(fixed) != 1:
                raise ValueError("Native face does not match a complete scoped box side")
            axis = fixed[0]; side = (local_indices[0] >> axis) & 1
            outward = [float(matrix[k][axis]) * (1 if side else -1) for k in range(3)]
            if not self._same_xyz(normal, outward):
                raise ValueError("Native plane outward orientation/frame mismatch")
            for v in corners:
                signed = sum((coords[v][k] - location[k]) * normal[k] for k in range(3))
                if signed != 0:
                    raise ValueError("Native planar surface does not contain connected corners")
            face_rows.append({"face_id": face_id, "local_axis": axis, "side": side,
                              "plane_location_mm": location, "outward_normal": normal,
                              "orientation": orientation, "vertex_ids": sorted(corners),
                              "adaptor_transform": self._matrix(adaptor.Trsf())})
            cycles.append({"face_id": face_id, "edges": cycle})
        if len({(f["local_axis"], f["side"]) for f in face_rows}) != 6:
            raise ValueError("Native planes do not cover all six scoped sides")
        for adjacent in incidence:
            if (len(adjacent) != 2 or adjacent[0]["face_id"] == adjacent[1]["face_id"] or
                    adjacent[0]["orientation"] == adjacent[1]["orientation"]):
                raise ValueError("Native shell edge incidence is not closed and consistently oriented")
        facts = {"schema_version": 1, "record_kind": "pv071-box-boundary-facts",
                 "recipe_intervals": list(map(list, zip(recipe["low_mm"], recipe["high_mm"]))),
                 "vertices": [{"vertex_id": i, "coordinates_mm": c} for i, c in enumerate(coords)],
                 "edge_lines": edge_rows, "face_planes": face_rows, "face_edge_cycles": cycles,
                 "edge_face_incidence": [{"edge_id": i, "faces": x} for i, x in enumerate(incidence)],
                 "shells": [{"shell_id": 0, "closed": shell.Closed(), "orientation": str(shell.Orientation())}],
                 "solid": {"solid_id": 0, "valid": self._b["BRepCheck_Analyzer"](solid).IsValid(),
                           "orientation": str(solid.Orientation()), "signed_volume_mm3": self._props(solid, 3)[0]},
                 "stable_readback": None}
        if len(_canonical(facts)) > 12288:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: boundary-facts partition")
        return facts

    def _prepared(self, raw, raw_cap, gzip_cap):
        if type(raw) is not bytes or not raw or len(raw) > raw_cap:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: expanded component")
        import zlib as _obs_native_zlib
        compressor = _obs_native_zlib.compressobj(9, _obs_native_zlib.DEFLATED, -15)
        compressed = 18
        for start in range(0, len(raw), 65536):
            compressed += len(compressor.compress(raw[start:start + 65536]))
            if compressed > gzip_cap:
                raise ValueError("OUTPUT_COMPONENT_LIMIT: prepared gzip component")
        compressed += len(compressor.flush())
        if compressed > gzip_cap:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: prepared gzip component")
        return raw

    def _retain(self, kind, raw, raw_cap, gzip_cap, links=()):
        raw = self._prepared(raw, raw_cap, gzip_cap)
        unique = []
        for ref in links:
            if ref is not None and ref not in unique:
                self._store.read_blob(ref)
                unique.append(ref)
        if len(unique) > 16:
            raise ValueError("INDEX_TEMPLATE_LIMIT: native evidence links")
        ref = self._store.retain_blob("C03", kind, raw, links=unique)
        if ref["expanded_bytes"] != len(raw) or ref["compressed_bytes"] > gzip_cap:
            raise ValueError("Stored component differs from bounded preparation")
        return ref

    def _local(self, envelope, section):
        if envelope[section] is None:
            return None
        return {"section": section, "section_sha256": _obs_native_sha(_canonical(envelope[section]))}

    def _section_ref(self, blob, envelope, section):
        local = self._local(envelope, section)
        return None if local is None else {"blob": deepcopy(blob), **local}

    def _section(self, ref):
        _obs_native_closed(ref, ("blob", "section", "section_sha256"), "SectionRef")
        envelope = _closure_json(self._store.read_blob(ref["blob"]))
        _obs_native_closed(envelope, ("schema_version", "record_kind", "native_state", "boundary_facts",
            "box_conformance", "binding", "unavailable_reasons"), "ShapeEnvelope")
        if (type(envelope["schema_version"]) is not int or envelope["schema_version"] != 1 or
                envelope["record_kind"] != "pv071-shape-envelope" or
                ref["section"] not in ("native_state", "boundary_facts", "box_conformance", "binding") or
                envelope[ref["section"]] is None or
                _obs_native_sha(_canonical(envelope[ref["section"]])) != ref["section_sha256"]):
            raise ValueError("Observer section hash/reference mismatch")
        self._envelope_bounds(envelope)
        binding = envelope["binding"]
        for section, key in (("native_state", "native_state_section"),
                             ("boundary_facts", "boundary_facts_section"),
                             ("box_conformance", "box_conformance_section")):
            if binding[key] != self._local(envelope, section):
                raise ValueError("Observer sibling section binding mismatch")
        if binding["observer_scope_sha256"] != self._scope_sha or binding["target_case_credit"] is not False:
            raise ValueError("Observer section source authority mismatch")
        self._source_resolve(binding["source_record_ref"])
        state = envelope["native_state"]
        if type(state["schema_version"]) is not int or state["schema_version"] != 2:
            raise ValueError("NativeShapeState requires adopted schema_version2")
        _obs_native_topology_decode(state["occurrences"])
        self._store.read_blob(state["raw_brep_ref"])
        return deepcopy(envelope[ref["section"]])

    def _envelope_bounds(self, envelope):
        state = envelope["native_state"]
        if type(state.get("schema_version")) is not int or state["schema_version"] != 2:
            raise ValueError("NativeShapeState requires adopted schema_version2")
        _obs_native_topology_decode(state["occurrences"])
        for name, cap in (("native_state", 40960), ("boundary_facts", 12288),
                          ("binding", 6144), ("box_conformance", 2048)):
            if envelope[name] is not None and len(_canonical(envelope[name])) > cap:
                raise ValueError("OUTPUT_COMPONENT_LIMIT: " + name + " partition")
        wrapper = {k: (None if k in ("native_state", "boundary_facts", "binding", "box_conformance") else v)
                   for k, v in envelope.items()}
        if len(_canonical(wrapper)) > 2048 or len(_canonical(envelope)) > 63488:
            raise ValueError("OUTPUT_COMPONENT_LIMIT: complete ShapeEnvelope")
        self._prepared(_canonical(envelope), 65536, 131072)

    def _registration_id(self, operand_id):
        index = _closure_json((self._store.root / "index.json").read_bytes())
        return "R" + _obs_native_sha(_canonical([index["attempt_id"], self._scope_sha, operand_id]))[:40]

    def _lineage(self, operand_id, original=None):
        spec = self._scope["operands"][operand_id]
        kind = {"caller-source": "source", "automatic-derived": "derived", "automatic-readback": "readback"}[spec["registration"]]
        return {"kind": kind, "parent_query_id": spec["parent_query_id"],
                "result_operand_id": spec["original_operand_id"] if kind == "readback" else
                                     (operand_id if kind == "derived" else None),
                "original_registration_id": None if original is None else original["registration_id"],
                "exact_retained_input_brep_ref": None if original is None else original["raw_brep_ref"]}

    def _capture(self, operand_id, shape, *, original=None, parents=(), partial_refs=None):
        spec = self._scope["operands"][operand_id]
        registration_id = self._registration_id(operand_id)
        raw = self._b["serialize_shape"](shape)
        self._prepared(raw, 65536, 131072)
        # Raw stream first; no section or BREP refers to a future envelope.
        raw_ref = self._retain("brep", raw, 65536, 131072)
        if partial_refs is not None:
            partial_refs.append(raw_ref)
        state, measured_raw, nodes = self._measure(shape, raw_ref)
        if raw != measured_raw:
            raise ValueError("Native stream changed during retention")
        boundary = self._boundary(shape, nodes, spec["recipe_id"])
        envelope = {"schema_version": 1, "record_kind": "pv071-shape-envelope",
                    "native_state": state, "boundary_facts": boundary,
                    "box_conformance": None, "binding": None,
                    "unavailable_reasons": {"boundary_facts": None if boundary is not None else "no scoped box recipe",
                                            "box_conformance": None if boundary is not None else "no scoped box recipe"}}
        if boundary is not None:
            readback_ids = [k for k, v in self._scope["operands"].items()
                            if v["original_operand_id"] == operand_id and v["registration"] == "automatic-readback"]
            envelope["box_conformance"] = {"schema_version": 1,
                "record_kind": "pv071-axis-aligned-box-conformance", "validator": "axis_aligned_box_v1",
                "operand_id": operand_id, "registration_id": registration_id,
                "recipe_ref": self._source("recipes", spec["recipe_id"]),
                "native_state_section": self._local(envelope, "native_state"),
                "boundary_facts_section": self._local(envelope, "boundary_facts"),
                "required_readback_operand_id": readback_ids[0] if len(readback_ids) == 1 else None,
                "validation": "conformant", "reason_codes": []}
        lineage = self._lineage(operand_id, original)
        envelope["binding"] = {**self._base("pv071-envelope-binding"),
            "observer_scope_sha256": self._scope_sha, "operand_id": operand_id,
            "registration_id": registration_id, "occurrence_id": spec["occurrence_id"],
            "expected_multiplicity": spec["expected_multiplicity"],
            "physical_owner_ids": spec["physical_owner_ids"], "role": spec["role"],
            "source_identity": spec["source_identity"], "source_record_ref": spec["source_record_ref"],
            "frame_key": self._scope["frames"][spec["frame_id"]], "lineage": lineage,
            "parent_state_keys": list(parents), "native_state_section": self._local(envelope, "native_state"),
            "boundary_facts_section": self._local(envelope, "boundary_facts"),
            "box_conformance_section": self._local(envelope, "box_conformance")}
        self._envelope_bounds(envelope)
        # Full parent StateKeys stay in the payload. Each parent envelope already
        # reaches its own stream/context and ancestors; repeat no ancestor edge.
        links = [raw_ref]
        if parents:
            links.extend(parent["native_state_ref"]["blob"] for parent in parents)
        else:
            links.append(self._context_ref)
        blob = self._retain("state", _canonical(envelope), 65536, 131072, links)
        if partial_refs is not None:
            partial_refs.append(blob)
        native_ref = self._section_ref(blob, envelope, "native_state")
        key = {"operand_id": operand_id, "registration_id": registration_id,
               "source_record_ref": spec["source_record_ref"], "native_state_ref": native_ref,
               "raw_brep_ref": raw_ref, "lineage": lineage}
        facts = {"native_state_ref": native_ref,
                 "bounds_state_ref": native_ref if state["bounds_mm"] is not None else None,
                 "box_conformance_ref": self._section_ref(blob, envelope, "box_conformance")}
        ref = {**self._base("pv071-operand-ref"), "observer_scope_sha256": self._scope_sha,
               "operand_state_key": key, "binding_ref": self._section_ref(blob, envelope, "binding"),
               "fact_refs": facts, "readback_state_key": None, "readback_binding_ref": None,
               "readback_fact_refs": None, "representation": {"status": "unavailable",
                   "serialized_bytes_identical": None, "native_readouts_equal": None,
                   "required_query_ids": [], "reason": "readback registration not attached"}}
        return {"shape": shape, "ref": ref, "state": state, "boundary": boundary, "raw": raw,
                "parents": deepcopy(list(parents)), "original": deepcopy(original)}

    def _readout(self, state):
        result = {k: deepcopy(v) for k, v in state.items() if k != "raw_brep_ref"}
        result["occurrences"] = _obs_native_topology_decode(state["occurrences"])
        return _canonical(result)

    def _pair(self, operand_id, shape, readback_id, *, parents=()):
        original = self._capture(operand_id, shape, parents=parents)
        self._operands[operand_id] = original
        self._attach_readback(original, readback_id)
        return original

    def _attach_readback(self, original, readback_id, *, partial_refs=None):
        """A primary is already retained/published before readback can fail."""
        key = original["ref"]["operand_state_key"]
        try:
            input_raw = self._store.read_blob(key["raw_brep_ref"])
            readback_shape = self._b["deserialize_shape"](input_raw)
            readback = self._capture(readback_id, readback_shape, original=key, parents=[key], partial_refs=partial_refs)
        except Exception as exc:
            original["ref"]["representation"] = {"status": "unavailable", "serialized_bytes_identical": None,
                "native_readouts_equal": None, "required_query_ids": [],
                "reason": "actual retained-input native readback failed: " + type(exc).__name__ + ": " + str(exc)[:256]}
            raise
        ref = original["ref"]
        ref.update(readback_state_key=readback["ref"]["operand_state_key"],
                   readback_binding_ref=readback["ref"]["binding_ref"],
                   readback_fact_refs=readback["ref"]["fact_refs"])
        bytes_equal = original["raw"] == readback["raw"]
        readouts_equal = (self._readout(original["state"]) == self._readout(readback["state"]) and
                          _canonical(original["boundary"]) == _canonical(readback["boundary"]))
        representation = {"status": "nonsuspect" if bytes_equal and readouts_equal else "suspect",
                          "serialized_bytes_identical": bytes_equal, "native_readouts_equal": readouts_equal,
                          "required_query_ids": [], "reason": "actual retained original/readback facts compared; precommit boundary stable_readback remains pending" if bytes_equal and readouts_equal else
                          "distinct retained native readback representation requires scoped directed material comparison"}
        ref["representation"] = deepcopy(representation)
        # A readback state is itself backed by its actual retained parse/serialize
        # observation; it may refer to this already-retained original for equality.
        rbref = readback["ref"]
        rbref["representation"] = deepcopy(representation)
        self._operands[key["operand_id"]], self._operands[readback_id] = original, readback
        return readback

    def register_operand(self, operand_id, native_shape):
        if type(operand_id) is not str or operand_id not in self._scope["operands"]:
            raise ValueError("Unknown scoped operand ID")
        spec = self._scope["operands"][operand_id]
        if spec["registration"] != "caller-source" or operand_id in self._operands:
            raise ValueError("Only new scoped caller-source registration is permitted")
        readbacks = [k for k, v in self._scope["operands"].items()
                     if v["registration"] == "automatic-readback" and v["original_operand_id"] == operand_id]
        if len(readbacks) != 1:
            raise ValueError("Source registration requires one scoped automatic readback")
        try:
            # Validate actual full boundary before retaining registration. No
            # constructor, expected-volume label or input corners supply authority.
            state, raw, nodes = self._measure(native_shape, None)
            if state["classification"] != "positive-3D":
                raise ValueError("Source operand requires positive native box material")
            self._boundary(native_shape, nodes, spec["recipe_id"])
            registered = self._pair(operand_id, native_shape, readbacks[0])
            return deepcopy(registered["ref"])
        except Exception as exc:
            self._failed = True
            raise _obs_native_fail("validation", "Actual scoped operand validation failed: " + str(exc)) from exc

    def _operand_resolve(self, ref):
        if type(ref) is not dict or type(ref.get("operand_state_key")) is not dict:
            raise ValueError("Malformed operand state reference")
        key = ref["operand_state_key"]
        actual = self._operands.get(key.get("operand_id"))
        if actual is None or _canonical(ref) != _canonical(actual["ref"]):
            raise ValueError("Operand state/reference binding mismatch")
        for field in ("binding_ref",):
            self._section(ref[field])
        for state_key, binding_key in (("operand_state_key", "binding_ref"),
                                      ("readback_state_key", "readback_binding_ref")):
            state_key = ref[state_key]
            if state_key is None:
                continue
            state = self._section(state_key["native_state_ref"])
            binding = self._section(ref[binding_key])
            if (state["raw_brep_ref"] != state_key["raw_brep_ref"] or
                    binding["registration_id"] != state_key["registration_id"] or
                    binding["lineage"] != state_key["lineage"]):
                raise ValueError("Native state lineage/binding mismatch")
            self._source_resolve(state_key["source_record_ref"])
            self._store.read_blob(state_key["raw_brep_ref"])
        for facts_key in ("fact_refs", "readback_fact_refs"):
            if ref[facts_key] is not None:
                for fact in ref[facts_key].values():
                    if fact is not None:
                        self._section(fact)
        return actual

    def _audit_envelope(self):
        report = self._store.audit()
        index_raw = (self._store.root / "index.json").read_bytes()
        index = _closure_json(index_raw)
        def metadata(name):
            path = self._store.root / name
            if not path.exists():
                return None
            raw = path.read_bytes()
            return {"bytes": len(raw), "sha256": _obs_native_sha(raw)}
        roots = [self._context_ref]
        # All registered inputs used by this node/group are selected below;
        # unrelated earlier fixture registrations do not consume the sixteen roots.
        return {"schema_version": 1, "store_audit": report, "index_document": index,
                "metadata_files": {"index": {"bytes": len(index_raw), "sha256": _obs_native_sha(index_raw)},
                                   "current": metadata("current.json"), "rows_index": metadata("rows/index.json")},
                "scope_sha256": self._scope_sha, "input_root_refs": roots}

    def _forecast(self, query_id):
        envelope = self._audit_envelope()
        group = self._scope["groups"][self._scope["queries"][query_id]["group_id"]]
        for query in group["query_ids"]:
            for operand_id in self._scope["queries"][query]["ordered_operand_ids"]:
                registered = self._operands.get(operand_id)
                if registered is not None:
                    for root in (registered["ref"]["operand_state_key"]["native_state_ref"]["blob"],
                                 registered["ref"]["readback_state_key"]["native_state_ref"]["blob"]
                                 if registered["ref"]["readback_state_key"] is not None else None):
                        if root is not None and root not in envelope["input_root_refs"]:
                            envelope["input_root_refs"].append(root)
        if len(envelope["input_root_refs"]) > 16:
            raise ValueError("INDEX_TEMPLATE_LIMIT: input roots")
        return forecast_observation_storage(self._scope, query_id, audit=envelope, limits=self._store.limits)

    def _native_template(self, query_id):
        """Full-row accepted-output sizing, never native outcome evidence.

        These source-bound fixture topologies follow the exact interval recipes.
        The explicitly adopted V4 positional codec retains every full row without
        changing native identity, source constructor readouts or the partition.
        """
        if query_id not in self._scope["queries"]:
            raise ValueError("Unknown fixture output template")
        empty = {"QCONTAIN", "QREADBACK", "QROT", "QSELF", "QSEP", "QSEP2", "QTHREEF", "QTHREER"}
        box = {"QCUTF", "QEMPTY", "QFUSE", "QHIGH", "QLOW", "QPOS", "QTHREE"}
        if query_id in empty:
            counts, unique, classification, dimension = {"COMPOUND": 1}, {"COMPOUND": 1}, "valid-empty-material", -1
        elif query_id in box:
            counts = {"COMPOUND": 1, "SOLID": 1, "SHELL": 1, "FACE": 6, "WIRE": 6, "EDGE": 24, "VERTEX": 48}
            unique = {"COMPOUND": 1, "SOLID": 1, "SHELL": 1, "FACE": 6, "WIRE": 6, "EDGE": 12, "VERTEX": 8}
            classification, dimension = "positive-3D", 3
        elif query_id in ("QFRAGMENT", "QREVERSE", "QCUTR"):
            # QCUTR = BOVER minus A is a single box, unlike BIG minus UNIT.
            if query_id == "QCUTR":
                counts = {"COMPOUND": 1, "SOLID": 1, "SHELL": 1, "FACE": 6, "WIRE": 6, "EDGE": 24, "VERTEX": 48}
                unique = {"COMPOUND": 1, "SOLID": 1, "SHELL": 1, "FACE": 6, "WIRE": 6, "EDGE": 12, "VERTEX": 8}
            else:
                solid_count = 2 if query_id == "QFRAGMENT" else 1
                counts = {"COMPOUND": 1, "SOLID": solid_count, "SHELL": 2, "FACE": 12, "WIRE": 12, "EDGE": 48, "VERTEX": 96}
                unique = {"COMPOUND": 1, "SOLID": solid_count, "SHELL": 2, "FACE": 12, "WIRE": 12, "EDGE": 24, "VERTEX": 16}
            classification, dimension = "positive-3D", 3
        elif query_id == "QTOUCH":
            counts = {"COMPOUND": 1, "FACE": 1, "WIRE": 1, "EDGE": 4, "VERTEX": 8}
            unique = {"COMPOUND": 1, "FACE": 1, "WIRE": 1, "EDGE": 4, "VERTEX": 4}
            classification, dimension = "boundary-only", 2
        else:
            raise ValueError("SHAPE_ENVELOPE_TEMPLATE_LIMIT: no complete source-bound output class")
        maximum_number = -2.2250738585072014e-308
        raw_ref = {"kind": "brep", "path": "objects/" + "f" * 64 + ".gz", "sha256": "f" * 64,
                   "compressed_bytes": 131072, "expanded_sha256": "f" * 64, "expanded_bytes": 65536}
        rows = []
        for kind, count in counts.items():
            for _ in range(count):
                row = {"type": "TopAbs_" + kind, "orientation": "TopAbs_Orientation.TopAbs_FORWARD" if kind == "SOLID" else
                       "TopAbs_Orientation.TopAbs_REVERSED", "placement": [[1.0, 0.0, 0.0, 0.0],
                       [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]], "flags": [False] * 7}
                if kind in ("FACE", "EDGE", "VERTEX"):
                    row["tolerance_mm_hex"] = (1e-7).hex()
                rows.append(row)
        component = {"occurrence_index": 172, "orientation": "TopAbs_Orientation.TopAbs_FORWARD",
                     "signed_volume_mm3": abs(maximum_number), "bounds_mm": [[maximum_number] * 3, [maximum_number] * 3],
                     "com_mm": [maximum_number] * 3, "central_inertia": [[maximum_number] * 3 for _ in range(3)]}
        state = {"schema_version": 2, "record_kind": "pv071-native-shape-state", "raw_brep_ref": raw_ref,
                 "null": False, "valid": True, "shape_type": "TopAbs_COMPOUND", "occurrences": _obs_native_topology_encode(rows),
                 "unique_topology_counts": {"TopAbs_" + k: unique.get(k, 0) for k in
                     ("COMPOUND", "COMPSOLID", "SOLID", "SHELL", "FACE", "WIRE", "EDGE", "VERTEX", "SHAPE")},
                 "classification": classification, "effective_dimension": dimension,
                 "signed_volume_mm3": abs(maximum_number) if dimension == 3 else 0.0,
                 "surface_area_mm2": abs(maximum_number) if dimension >= 2 else None,
                 "linear_length_mm": None, "bounds_mm": [[maximum_number] * 3, [maximum_number] * 3] if dimension >= 0 else None,
                 "com_mm": [maximum_number] * 3 if dimension >= 1 else None,
                 "central_inertia": [[maximum_number] * 3 for _ in range(3)] if dimension >= 1 else None,
                 "inertia_units": "mm5" if dimension == 3 else "mm4" if dimension == 2 else None,
                 "solid_components": [deepcopy(component) for _ in range(unique.get("SOLID", 0))],
                 "undefined_reasons": {"bounds": None, "com": None, "inertia": None, "area": None,
                     "length": "linear measure not applicable to selected material dimension"}}
        return state

    def _template_gate(self, query_id, forecast):
        group = self._scope["groups"][self._scope["queries"][query_id]["group_id"]]
        for q in group["query_ids"]:
            if q in self._observations:
                continue
            template = self._native_template(q)
            raw = _canonical(template)
            if len(raw) > 40960:
                denied = deepcopy(forecast)
                denied["admitted"] = False
                denied["reason_codes"] = sorted(set([*denied["reason_codes"], "SHAPE_ENVELOPE_TEMPLATE_LIMIT"]))
                raise _obs_native_fail("preflight", "Full native-state template exceeds fixed40KiB partition; " +
                    q + " bytes=" + str(len(raw)) + " SHA256=" + _obs_native_sha(raw), forecast=denied)
            self._prepared(raw, 40960, 131072)
            self._other_templates(q, template, forecast)

    def _other_templates(self, query_id, state, forecast):
        """Render full bounded envelopes and durable frames before Perform.

        Refuse unknown complete templates. Numeric placeholders here bound byte
        width only; none is retained or offered as an actual geometry observation.
        """
        query = self._scope["queries"][query_id]
        max_blob = {"kind": "state", "path": "objects/" + "f" * 64 + ".gz", "sha256": "f" * 64,
                    "compressed_bytes": 131072, "expanded_sha256": "f" * 64, "expanded_bytes": 65536}
        def section(name):
            return {"blob": deepcopy(max_blob), "section": name, "section_sha256": "f" * 64}
        def sized(value):
            if type(value) is float:
                return -2.2250738585072014e-308
            if type(value) is list:
                return [sized(v) for v in value]
            if type(value) is dict:
                return {k: sized(v) for k, v in value.items()}
            return deepcopy(value)
        def key(operand_id):
            if operand_id in self._operands:
                return deepcopy(self._operands[operand_id]["ref"]["operand_state_key"])
            spec = self._scope["operands"][operand_id]
            original_id = spec["original_operand_id"]
            return {"operand_id": operand_id, "registration_id": self._registration_id(operand_id),
                    "source_record_ref": spec["source_record_ref"], "native_state_ref": section("native_state"),
                    "raw_brep_ref": deepcopy(state["raw_brep_ref"]),
                    "lineage": {"kind": "readback" if original_id is not None else "derived",
                                "parent_query_id": spec["parent_query_id"],
                                "result_operand_id": original_id if original_id is not None else operand_id,
                                "original_registration_id": self._registration_id(original_id) if original_id is not None else None,
                                "exact_retained_input_brep_ref": deepcopy(state["raw_brep_ref"]) if original_id is not None else None}}
        def envelope(operand_id, native_state, parents):
            spec = self._scope["operands"][operand_id]
            boundary = None
            if spec["recipe_id"] is not None:
                source = next((x["boundary"] for x in self._operands.values() if x["boundary"] is not None), None)
                if source is None:
                    raise ValueError("SHAPE_ENVELOPE_TEMPLATE_LIMIT: complete boundary template unavailable")
                boundary = sized(source)
                recipe = self._scope["recipes"][spec["recipe_id"]]
                boundary["recipe_intervals"] = list(map(list, zip(recipe["low_mm"], recipe["high_mm"])))
            result = {"schema_version": 1, "record_kind": "pv071-shape-envelope", "native_state": native_state,
                      "boundary_facts": boundary, "box_conformance": None, "binding": None,
                      "unavailable_reasons": {"boundary_facts": None if boundary is not None else "no scoped box recipe",
                                              "box_conformance": None if boundary is not None else "no scoped box recipe"}}
            if boundary is not None:
                result["box_conformance"] = {"schema_version": 1, "record_kind": "pv071-axis-aligned-box-conformance",
                    "validator": "axis_aligned_box_v1", "operand_id": operand_id,
                    "registration_id": self._registration_id(operand_id), "recipe_ref": self._source("recipes", spec["recipe_id"]),
                    "native_state_section": self._local(result, "native_state"), "boundary_facts_section": self._local(result, "boundary_facts"),
                    "required_readback_operand_id": query["readback_operand_id"] if operand_id == query["result_operand_id"] else None,
                    "validation": "conformant", "reason_codes": []}
            result["binding"] = {**self._base("pv071-envelope-binding"), "observer_scope_sha256": self._scope_sha,
                "operand_id": operand_id, "registration_id": self._registration_id(operand_id), "occurrence_id": spec["occurrence_id"],
                "expected_multiplicity": spec["expected_multiplicity"], "physical_owner_ids": spec["physical_owner_ids"],
                "role": spec["role"], "source_identity": spec["source_identity"], "source_record_ref": spec["source_record_ref"],
                "frame_key": self._scope["frames"][spec["frame_id"]], "lineage": key(operand_id)["lineage"],
                "parent_state_keys": parents, "native_state_section": self._local(result, "native_state"),
                "boundary_facts_section": self._local(result, "boundary_facts"),
                "box_conformance_section": self._local(result, "box_conformance")}
            return result
        try:
            parents = [key(i) for i in query["ordered_operand_ids"]]
            result_template = envelope(query["result_operand_id"], deepcopy(state), parents)
            readback_template = envelope(query["readback_operand_id"], deepcopy(state), [key(query["result_operand_id"])])
            self._envelope_bounds(result_template)
            self._envelope_bounds(readback_template)
            for operand_id in query["ordered_operand_ids"]:
                if operand_id in self._operands:
                    actual = self._operands[operand_id]
                    self._envelope_bounds(envelope(operand_id, deepcopy(actual["state"]), actual["parents"]))
            # Count every prospective root/ledger/DAG edge without deduplication
            # credit. Required ancestor refs remain transitively reachable.
            input_links = 0
            for operand_id in query["ordered_operand_ids"]:
                spec = self._scope["operands"][operand_id]
                parent_count = (1 if spec["registration"] == "automatic-readback" else
                                2 if spec["registration"] == "automatic-derived" else 0)
                input_links += 2 * (1 + parent_count if parent_count else 2)
            # Four already-budgeted captures (two after states, primary,
            # readback) may retain a raw stream before their envelope fails.
            # Include their direct partial-stream links without dedup credit.
            logical = 15 + 16 + input_links + 3 + 2 + 7 + 1 + 4
            if logical > 64:
                raise ValueError("INDEX_TEMPLATE_LIMIT: " + str(logical) + " complete logical entries exceed64")
            # Exact public ledger frame schema, framing and maximum named refs.
            index = _closure_json((self._store.root / "index.json").read_bytes())
            def frame(phase, count, sequence):
                row = {"schema_version": 2, "stage_id": self._scope["stage_id"],
                       "source_sha256": self._scope["project_source_sha256"], "attempt_id": index["attempt_id"],
                       "case_id": "C03", "shard_id": "C03-47", "frame_seq": sequence,
                       "op_id": query_id, "phase": phase, "previous_frame_sha256": "f" * 64,
                       "refs": ["diagnostic:" + "f" * 64] * count}
                return len(_canonical(row)) + 36
            if frame("BEGIN", 5, 99998) + frame("RESULT", 11, 99999) > 4096:
                raise ValueError("INDEX_TEMPLATE_LIMIT: complete BEGIN/RESULT pair exceeds4096")
            # Actual fully rendered summary rows depend on committed receipts and
            # candidates; source-bound reference/row templates are required here.
            summary = self._summary_template(self._scope["groups"][query["group_id"]], key, section)
            self._prepared(_canonical(summary), 65536, 131072)
        except (ValueError, KeyError, TypeError) as exc:
            denied = deepcopy(forecast)
            denied["admitted"] = False
            reason = "INDEX_TEMPLATE_LIMIT" if "INDEX_TEMPLATE_LIMIT" in str(exc) else "SHAPE_ENVELOPE_TEMPLATE_LIMIT"
            denied["reason_codes"] = sorted(set([*denied["reason_codes"], reason]))
            raise _obs_native_fail("preflight", "Complete source-bound native template refused: " + str(exc), forecast=denied) from exc

    def _summary_template(self, group, key, section):
        index = _closure_json((self._store.root / "index.json").read_bytes())
        rows = []
        for query_id in group["query_ids"]:
            query = self._scope["queries"][query_id]
            receipt = {"attempt_id": index["attempt_id"], "case_id": "C03", "op_id": query_id,
                       "shard_id": "C03-47", "frame_seq": 99999, "committed_bytes": 65536,
                       "prefix_sha256": "f" * 64, "state": "COMMITTED"}
            proof_rows = []
            a, b = map(key, query["ordered_operand_ids"])
            for proof_id in query["proof_spec_ids"]:
                spec = self._scope["proof_specs"][proof_id]
                binding = {"mode": "qualification", "evidence_role": "observer-qualification",
                    "target_case_credit": False, "case_id": "C03", "observer_scope_sha256": self._scope_sha,
                    "case_plan_sha256": None, "case_plan_absence_reason": "qualification-only", "query_id": query_id,
                    "operation": query["operation"], "query_role": query["query_role"], "direction": query["direction"],
                    "argument_state_key": a, "tool_state_key": b, "world_frame_key": self._scope["frames"][query["frame_id"]],
                    "phase_key": query["phase"], "parent_observation_id": "O" + "f" * 40,
                    "producer_receipt_ref": self._producer_ref, "owning_boolean_state_ref": section("native_state")["blob"],
                    "operation_receipt_ref": receipt}
                _obs_native_proof_binding_record(binding)
                fact_names = {"strict_axis_separation_v1": ("argument_bounds_state_ref", "tool_bounds_state_ref"),
                              "box_containment_v1": ("argument_box_conformance_ref", "tool_box_conformance_ref"),
                              "same_registered_instance_v1": ("argument_native_state_ref", "tool_native_state_ref")}[spec["proof_rule"]]
                proof = {"schema_version": 1, "proof_rule": spec["proof_rule"], "source_proof_spec_ref": self._source("proof_specs", proof_id),
                         "binding": binding, "fact_refs": {name: section("box_conformance" if "conformance" in name else "native_state")
                                                               for name in fact_names}, "proof_ref_sha256": "f" * 64}
                proof_rows.append({"proof_ref": proof, "valid": True, "reason_codes": []})
            rows.append({"query_id": query_id, "observation_id": "O" + "f" * 40, "status": "incomplete",
                         "classification": "valid-empty-material", "signed_volume_mm3": -2.2250738585072014e-308,
                         "reason_codes": ["MISSING_DEPENDENCY", "UNQUALIFIED_READBACK", "GROUP_NOT_CLOSED"],
                         "operation_receipt_ref": receipt, "dependency_receipts": [deepcopy(receipt), deepcopy(receipt)],
                         "proof_results": proof_rows, "observation_refs": {"boolean_state_ref": section("native_state")["blob"],
                             "diagnostics_ref": {**section("native_state")["blob"], "kind": "diagnostic"},
                             "result_state_key": key(query["result_operand_id"]), "readback_state_key": key(query["readback_operand_id"])}})
        return {**self._base("pv071-observer-group-summary"), "group_id": group["group_id"],
                "observer_scope_sha256": self._scope_sha, "producer_receipt_ref": self._producer_ref,
                "native_case_completion": False, "rows": rows}

    def _receipt(self, query_id):
        receipt = self._store.require_committed(query_id)
        index = _closure_json((self._store.root / "index.json").read_bytes())
        return {"attempt_id": index["attempt_id"], **receipt}

    def _perform_once(self, operation):
        """Only the same real owning operation's Perform; no alternate binding."""
        return operation.Perform()

    def _diagnostics(self, operation, partial):
        container = {"schema_version": 1, "record_kind": "pv071-boolean-diagnostics"}
        statuses = {}
        for name, method in (("errors", "DumpErrors"), ("warnings", "DumpWarnings")):
            stream = BytesIO()
            try:
                returned = getattr(operation, method)(stream)
                raw = stream.getvalue()
                if len(raw) > 65536:
                    raise ValueError("OUTPUT_COMPONENT_LIMIT: full native diagnostic stream exceeds 64KiB")
                statuses[name] = "normal-none" if returned is None else "non-none"
                container[name] = {"available": True, "raw_bytes": len(raw), "raw_sha256": _obs_native_sha(raw),
                                   "raw_base64": base64.b64encode(raw).decode("ascii"), "exception": None}
                if returned is not None:
                    partial.append({"stage": method, "type": "NonNoneReturn", "message": "native dump returned a value"})
            except Exception as exc:
                reason = {"type": type(exc).__name__, "message": str(exc)[:512]}
                partial.append({"stage": method, **reason})
                statuses[name] = "exception"
                container[name] = {"available": False, "raw_bytes": None, "raw_sha256": None,
                                   "raw_base64": None, "exception": reason}
        return container, statuses

    def _record(self, query_id, a, b):
        record = {**self._base("pv071-observation-ref"), "observer_scope_sha256": self._scope_sha,
                  "observation_id": "O" + _obs_native_sha(_canonical([self._registration_id(query_id), query_id]))[:40],
                  "query_id": query_id, "source_query_ref": self._source("queries", query_id),
                  "producer_receipt_ref": self._producer_ref, "argument_ref": deepcopy(a["ref"]),
                  "tool_ref": deepcopy(b["ref"]), "result_ref": None, "before_state_refs": [],
                  "after_state_refs": [None, None], "begin_receipt": None,
                  "boolean_state_ref": None, "diagnostics_ref": None, "failure_ref": None,
                  "operation_receipt_ref": None, "status": "partial", "storage_committed": False,
                  "proof_refs": [], "required_query_ids": []}
        group = self._scope["groups"][self._scope["queries"][query_id]["group_id"]]
        if query_id == group["primary_query_id"] and group["readback_policy"] == "qualification-directed-comparisons":
            record["required_query_ids"] = [q for q in group["query_ids"] if q != query_id]
        return record

    def observe_boolean(self, query_id):
        if type(query_id) is not str or query_id not in self._scope["queries"]:
            raise ValueError("Unknown observer query")
        if query_id in self._observations:
            raise ValueError("Observer query has already executed; no retry")
        query = self._scope["queries"][query_id]
        if self._failed:
            raise _obs_native_fail("validation", "A failed essential observer operation blocks dependent work")
        for dependency in query["dependencies"]:
            parent = self._observations.get(dependency["query_id"])
            if parent is None or parent["status"] != "recorded-clean" or not parent["storage_committed"]:
                raise _obs_native_fail("validation", "Missing clean committed source dependency")
            self._receipt(dependency["query_id"])
            if dependency["minimum"] == "measurement-eligible":
                if self._measurements.get(dependency["query_id"], {}).get("status") != "eligible":
                    raise _obs_native_fail("validation", "Missing eligible source dependency")
        ids = query["ordered_operand_ids"]
        if len(ids) != 2 or any(i not in self._operands for i in ids):
            raise ValueError("Query operands have no immutable scoped registration")
        operands = [self._operand_resolve(self._operands[i]["ref"]) for i in ids]
        for operand in operands:
            spec = self._scope["operands"][operand["ref"]["operand_state_key"]["operand_id"]]
            if spec["required_material"] == "qualified-derived":
                if self._measurements.get(spec["parent_query_id"], {}).get("status") != "eligible":
                    raise _obs_native_fail("validation", "General derived input lacks qualified parent")
        forecast = self._forecast(query_id)
        if not forecast["admitted"]:
            raise _obs_native_fail("preflight", "Complete native observation storage forecast refused", forecast=forecast)
        self._template_gate(query_id, forecast)
        # Recompute immediately before any retained before-state/BEGIN. The
        # forecast is a coherent reading, never an atomic resource reservation.
        fresh = self._forecast(query_id)
        if fresh["baseline_token"] != forecast["baseline_token"]:
            forecast = fresh
        if not forecast["admitted"]:
            raise _obs_native_fail("preflight", "Fresh native observation storage forecast refused", forecast=forecast)
        record = self._record(query_id, *operands)
        partial, before, after, result = [], [], [None, None], None
        retained_partial_refs, result_available = [], False
        operation = None
        try:
            for operand_id, operand in zip(ids, operands):
                current = self._capture(operand_id, operand["shape"], original=operand["original"], parents=operand["parents"])
                if current["state"] != operand["state"] or current["raw"] != operand["raw"]:
                    raise ValueError("Registered immutable operand changed before native operation")
                before.append(current)
            record["before_state_refs"] = [x["ref"]["operand_state_key"]["native_state_ref"] for x in before]
            # Before-state retention advances actual index generation and logical
            # counters even when content physically deduplicates. Forecast those
            # real fresh bytes again, immediately before BEGIN and the one Perform.
            forecast = self._forecast(query_id)
            if not forecast["admitted"]:
                raise _obs_native_fail("preflight", "Post-capture actual baseline forecast refused", forecast=forecast)
            self._template_gate(query_id, forecast)
            # Configuration belongs to this fresh native owner, never a filler,
            # callback, precomputed Boolean or arbitrary injected module.
            operation = self._b["BOPAlgo_BOP"]()
            args, tools = self._b["List_TopoDS_Shape"](), self._b["List_TopoDS_Shape"]()
            args.Append(operands[0]["shape"]); tools.Append(operands[1]["shape"])
            selected = getattr(self._b["BOPAlgo_Operation"], "BOPAlgo_" + query["operation"])
            operation.SetArguments(args); operation.SetTools(tools); operation.SetOperation(selected)
            operation.SetNonDestructive(True); operation.SetRunParallel(False)
            if (operation.NonDestructive() is not True or operation.RunParallel() is not False or
                    operation.Operation() != selected):
                raise ValueError("Owning native Boolean configuration was not retained")
            begin_refs = [self._context_ref]
            for current in before:
                for ref in (current["ref"]["operand_state_key"]["raw_brep_ref"],
                            current["ref"]["operand_state_key"]["native_state_ref"]["blob"]):
                    if ref not in begin_refs:
                        begin_refs.append(ref)
            self._store.begin_operation("C03", query_id, begin_refs)
            record["begin_receipt"] = deepcopy(self._store.audit()["current"])
        except NativeFailure:
            raise
        except Exception as exc:
            self._failed = True
            raise _obs_native_fail("retention" if record["begin_receipt"] is not None else "validation",
                                   "Native before-state/BEGIN failed: " + str(exc), record, forecast) from exc
        perform_return = "unavailable"
        try:
            returned = self._perform_once(operation)
            perform_return = "normal-none" if returned is None else "non-none"
            if returned is not None:
                partial.append({"stage": "Perform", "type": "NonNoneReturn", "message": "native Perform returned a value"})
        except Exception as exc:
            perform_return = "exception"
            partial.append({"stage": "Perform", "type": type(exc).__name__, "message": str(exc)[:512]})
        def status(method):
            try:
                value = getattr(operation, method)()
                if type(value) is not bool:
                    raise ValueError("Native status is not an exact bool")
                return value
            except Exception as exc:
                partial.append({"stage": method, "type": type(exc).__name__, "message": str(exc)[:512]})
                return None
        errors, warnings = status("HasErrors"), status("HasWarnings")
        report_type = None
        try:
            report = operation.GetReport()
            report_type = type(report).__module__ + "." + type(report).__name__
            if report is None or report_type != "OCP.OCP.Message.Message_Report":
                raise ValueError("Owning Message_Report binding unavailable")
        except Exception as exc:
            partial.append({"stage": "GetReport", "type": type(exc).__name__, "message": str(exc)[:512]})
        diagnostics, dump_status = self._diagnostics(operation, partial)
        try:
            record["diagnostics_ref"] = self._retain("diagnostic", _canonical(diagnostics), 196608, 262144)
            for i, (operand_id, operand) in enumerate(zip(ids, operands)):
                try:
                    after[i] = self._capture(operand_id, operand["shape"], original=operand["original"],
                                             parents=operand["parents"], partial_refs=retained_partial_refs)
                    record["after_state_refs"][i] = after[i]["ref"]["operand_state_key"]["native_state_ref"]
                    if (after[i]["state"] != before[i]["state"] or after[i]["raw"] != before[i]["raw"]):
                        raise ValueError("Native Boolean mutated its immutable operand")
                except (OSError,):
                    raise
                except Exception as exc:
                    partial.append({"stage": "operand-after-" + str(i), "type": type(exc).__name__, "message": str(exc)[:512]})
            try:
                actual_shape = operation.Shape()
                if actual_shape is None or actual_shape.IsNull():
                    raise ValueError("native Shape returned null")
                result_available = True
            except Exception as exc:
                partial.append({"stage": "Shape", "type": type(exc).__name__, "message": str(exc)[:512]})
            if result_available:
                try:
                    result = self._capture(query["result_operand_id"], actual_shape,
                        parents=[x["ref"]["operand_state_key"] for x in operands], partial_refs=retained_partial_refs)
                    self._operands[query["result_operand_id"]] = result
                    # Publish the actual primary now. Parsing/capturing readback
                    # cannot retroactively turn an accessible native Shape absent.
                    record["result_ref"] = deepcopy(result["ref"])
                except OSError:
                    raise
                except Exception as exc:
                    partial.append({"stage": "primary-result-capture", "type": type(exc).__name__, "message": str(exc)[:512]})
            if result is not None:
                try:
                    self._attach_readback(result, query["readback_operand_id"], partial_refs=retained_partial_refs)
                except OSError:
                    record["result_ref"] = deepcopy(result["ref"])
                    raise
                except Exception as exc:
                    partial.append({"stage": "result-readback", "type": type(exc).__name__, "message": str(exc)[:512]})
                record["result_ref"] = deepcopy(result["ref"])
                if result["ref"]["representation"]["status"] != "nonsuspect":
                    group = self._scope["groups"][query["group_id"]]
                    children = [q for q in group["query_ids"] if q != query_id]
                    if len(children) == 2 and query_id == group["primary_query_id"]:
                        record["required_query_ids"] = children
            native_failure = (perform_return != "normal-none" or errors is not False or warnings is not False or
                              bool(partial) or any(not diagnostics[n]["available"] for n in ("errors", "warnings")) or
                              any(diagnostics[n]["raw_bytes"] != 0 for n in ("errors", "warnings")))
            boolean = {"schema_version": 1, "record_kind": "pv071-owning-boolean-state", "query_id": query_id,
                       "algorithm": "BOPAlgo_BOP", "selected_operation": query["operation"],
                       "non_destructive": operation.NonDestructive(), "run_parallel": operation.RunParallel(),
                       "perform_return": perform_return, "has_errors": errors, "has_warnings": warnings,
                       "report_type": report_type, "errors_dump_return": dump_status["errors"],
                       "warnings_dump_return": dump_status["warnings"], "diagnostics_ref": record["diagnostics_ref"],
                       "result_available": result_available, "partial_failures": partial,
                       "operand_state_sections": {"argument_before": record["before_state_refs"][0],
                           "tool_before": record["before_state_refs"][1], "argument_after": record["after_state_refs"][0],
                           "tool_after": record["after_state_refs"][1], "result": None if result is None else
                           result["ref"]["operand_state_key"]["native_state_ref"], "readback": None if result is None or result["ref"]["readback_state_key"] is None else
                           result["ref"]["readback_state_key"]["native_state_ref"]}}
            if boolean["non_destructive"] is not True or boolean["run_parallel"] is not False or operation.Operation() != selected:
                native_failure = True
                partial.append({"stage": "configuration-after", "type": "ConfigurationChanged", "message": "native flags/operation changed"})
            output_refs = []
            for captured in after:
                if captured is not None:
                    output_refs.extend([captured["ref"]["operand_state_key"]["raw_brep_ref"],
                                        captured["ref"]["operand_state_key"]["native_state_ref"]["blob"]])
            if result is not None:
                for key_name in ("operand_state_key", "readback_state_key"):
                    if result["ref"][key_name] is not None:
                        output_refs.extend([result["ref"][key_name]["raw_brep_ref"], result["ref"][key_name]["native_state_ref"]["blob"]])
            orphan_refs = [ref for ref in retained_partial_refs if ref not in output_refs]
            output_refs.extend(orphan_refs)
            boolean_links = [record["diagnostics_ref"], *(ref["blob"] for ref in record["before_state_refs"]),
                             *(ref["blob"] for ref in record["after_state_refs"] if ref is not None)]
            if result is not None:
                boolean_links.extend(result["ref"][name]["native_state_ref"]["blob"]
                                     for name in ("operand_state_key", "readback_state_key") if result["ref"][name] is not None)
            # A raw stream captured before a state/parser failure stays reachable
            # in the same Boolean/failure/RESULT closure, without another blob.
            boolean_links.extend(orphan_refs)
            record["boolean_state_ref"] = self._retain("state", _canonical(boolean), 8192, 73728, boolean_links)
            output_refs.extend([record["boolean_state_ref"], record["diagnostics_ref"]])
            if native_failure:
                failure = {"schema_version": 1, "record_kind": "pv071-native-failure",
                           "query_id": query_id, "partial_failures": partial, "has_errors": errors,
                           "has_warnings": warnings, "boolean_state_ref": record["boolean_state_ref"],
                           "diagnostics_ref": record["diagnostics_ref"], "result_available": result_available,
                           "retained_partial_refs": retained_partial_refs}
                record["failure_ref"] = self._retain("diagnostic", _canonical(failure), 8192, 16384,
                                                      [record["boolean_state_ref"]])
                output_refs.append(record["failure_ref"])
            unique_outputs = []
            for ref in output_refs:
                if ref not in unique_outputs:
                    unique_outputs.append(ref)
            self._store.commit_operation(query_id, unique_outputs)
            record["operation_receipt_ref"] = self._receipt(query_id)
            record["storage_committed"] = True
            record["status"] = ("recorded-failed" if result is not None else "partial") if native_failure else "recorded-clean"
            self._observations[query_id] = deepcopy(record)
            if not native_failure:
                record["proof_refs"] = self._proof_candidates(record)
                self._observations[query_id] = deepcopy(record)
        except Exception as exc:
            self._failed = True
            self._observations[query_id] = deepcopy(record)
            raise _obs_native_fail("retention", "Native evidence retention/commit failed: " + str(exc), record, forecast) from exc
        if record["status"] != "recorded-clean":
            self._failed = True
            raise _obs_native_fail("native", "Actual owning native Boolean failed; retained diagnostics grant no eligibility", record, forecast)
        return deepcopy(record)

    def _proof_binding(self, observation):
        query = self._scope["queries"][observation["query_id"]]
        return _obs_native_proof_binding_record({"mode": "qualification", "evidence_role": "observer-qualification",
                "target_case_credit": False, "case_id": "C03",
                "observer_scope_sha256": self._scope_sha, "case_plan_sha256": None,
                "case_plan_absence_reason": "qualification-only", "query_id": query["query_id"],
                "operation": query["operation"], "query_role": query["query_role"],
                "direction": query["direction"],
                "argument_state_key": observation["argument_ref"]["operand_state_key"],
                "tool_state_key": observation["tool_ref"]["operand_state_key"],
                "world_frame_key": self._scope["frames"][query["frame_id"]], "phase_key": query["phase"],
                "parent_observation_id": observation["observation_id"],
                "producer_receipt_ref": self._producer_ref,
                "owning_boolean_state_ref": observation["boolean_state_ref"],
                "operation_receipt_ref": self._receipt(query["query_id"])})

    def _proof_candidates(self, observation):
        query = self._scope["queries"][observation["query_id"]]
        result = []
        for proof_id in query["proof_spec_ids"]:
            spec = self._scope["proof_specs"][proof_id]
            a, b = observation["argument_ref"], observation["tool_ref"]
            if spec["proof_rule"] == "strict_axis_separation_v1":
                facts = {"argument_bounds_state_ref": a["fact_refs"]["bounds_state_ref"],
                         "tool_bounds_state_ref": b["fact_refs"]["bounds_state_ref"]}
            elif spec["proof_rule"] == "box_containment_v1":
                facts = {"argument_box_conformance_ref": a["fact_refs"]["box_conformance_ref"],
                         "tool_box_conformance_ref": b["fact_refs"]["box_conformance_ref"]}
            elif spec["proof_rule"] == "same_registered_instance_v1":
                facts = {"argument_native_state_ref": a["fact_refs"]["native_state_ref"],
                         "tool_native_state_ref": b["fact_refs"]["native_state_ref"]}
            else:
                raise ValueError("Unsupported source proof rule")
            candidate = {"schema_version": 1, "proof_rule": spec["proof_rule"],
                         "source_proof_spec_ref": self._source("proof_specs", proof_id),
                         "binding": self._proof_binding(observation), "fact_refs": facts}
            candidate["proof_ref_sha256"] = _obs_native_sha(_canonical(candidate))
            try:
                self._proof_rule(candidate, observation)
            except ValueError as exc:
                if str(exc).startswith("Proof predicate unproven"):
                    continue
                raise
            result.append(candidate)
        return result

    def _conformance(self, ref, operand_ref):
        if ref is None:
            raise ValueError("Missing native whole-box conformance reference")
        actual = self._operand_resolve(operand_ref)
        if ref != operand_ref["fact_refs"]["box_conformance_ref"]:
            raise ValueError("Whole-box fact is bound to another operand")
        conformance = self._section(ref)
        key = operand_ref["operand_state_key"]
        if (conformance["validation"] != "conformant" or conformance["reason_codes"] or
                conformance["operand_id"] != key["operand_id"] or
                conformance["registration_id"] != key["registration_id"] or
                conformance["validator"] != "axis_aligned_box_v1"):
            raise ValueError("Native whole-box conformance is unavailable or misbound")
        envelope = _closure_json(self._store.read_blob(ref["blob"]))
        for name, section in (("native_state_section", "native_state"), ("boundary_facts_section", "boundary_facts")):
            if conformance[name] != self._local(envelope, section):
                raise ValueError("Native whole-boundary sibling facts changed")
        # Facts were generated from the real native owner and are re-resolved from
        # the retained stream; a caller conformant boolean is never accepted.
        if actual["boundary"] != envelope["boundary_facts"] or actual["state"] != envelope["native_state"]:
            raise ValueError("Whole-box native facts differ from immutable registration")
        # null is the truthful precommit state: the original envelope cannot
        # refer forward to its readback. Equality is resolved from the two actual
        # retained state/fact/stream references, never inferred from this null.
        if envelope["boundary_facts"]["stable_readback"] is not None:
            raise ValueError("Unexpected precommit boundary readback assertion")
        self._readback_evidence(operand_ref)
        return self._source_resolve(conformance["recipe_ref"]), envelope["boundary_facts"]

    def _actual_box_intervals(self, facts):
        """Exact world intervals of retained complete, strictly joined box facts."""
        def point(value):
            if type(value) is not list or len(value) != 3 or any(type(x) is not float or not math.isfinite(x) for x in value):
                raise ValueError("Proof predicate unproven: actual boundary coordinate unavailable")
            return tuple(Fraction.from_float(x) for x in value)
        vertices = {v["vertex_id"]: point(v["coordinates_mm"]) for v in facts["vertices"]}
        if len(vertices) != 8:
            raise ValueError("Proof predicate unproven: actual box needs eight unique connected vertices")
        axes = [sorted({p[k] for p in vertices.values()}) for k in range(3)]
        if any(len(axis) != 2 for axis in axes) or len(set(vertices.values())) != 8:
            raise ValueError("Proof predicate unproven: actual corners do not define positive box intervals")
        if set(vertices.values()) != {(x, y, z) for x in axes[0] for y in axes[1] for z in axes[2]}:
            raise ValueError("Proof predicate unproven: actual Cartesian corners missing")
        sides = set()
        for face in facts["face_planes"]:
            normal, location = point(face["outward_normal"]), point(face["plane_location_mm"])
            active = [k for k, v in enumerate(normal) if v]
            if len(active) != 1 or abs(normal[active[0]]) != 1:
                raise ValueError("Proof predicate unproven: actual plane axis is not exact")
            axis = active[0]; side = 1 if normal[axis] > 0 else 0
            ids = face["vertex_ids"]
            if (len(ids) != 4 or len(set(ids)) != 4 or any(i not in vertices for i in ids) or
                    location[axis] != axes[axis][side] or any(vertices[i][axis] != location[axis] for i in ids)):
                raise ValueError("Proof predicate unproven: actual side plane/corners disagree")
            sides.add((axis, side))
        if len(facts["face_planes"]) != 6 or len(sides) != 6:
            raise ValueError("Proof predicate unproven: six exact actual box planes missing")
        if len(facts["edge_lines"]) != 12:
            raise ValueError("Proof predicate unproven: twelve actual edges missing")
        seen_edges = set()
        for edge in facts["edge_lines"]:
            ids = edge["vertex_ids"]
            endpoints = [point(p) for p in edge["endpoints_mm"]]
            if (len(ids) != 2 or len(set(ids)) != 2 or any(i not in vertices for i in ids) or
                    set(endpoints) != {vertices[i] for i in ids}):
                raise ValueError("Proof predicate unproven: native parameter endpoints do not exactly join corners")
            changed = [k for k in range(3) if endpoints[0][k] != endpoints[1][k]]
            direction, location = point(edge["line_direction"]), point(edge["line_location_mm"])
            if (len(changed) != 1 or abs(direction[changed[0]]) != 1 or
                    any(direction[k] != 0 or location[k] != endpoints[0][k] for k in range(3) if k != changed[0])):
                raise ValueError("Proof predicate unproven: exact native supporting line/corner incidence missing")
            pair = frozenset(ids)
            if pair in seen_edges:
                raise ValueError("Proof predicate unproven: duplicate actual box edge")
            seen_edges.add(pair)
        return axes

    def _readback_evidence(self, operand):
        """Recompute equality from retained original/readback streams and facts.

        No native access or new blob is involved. The returned public flags are
        checked against this external-to-precommit-envelope comparison evidence.
        """
        own = operand["operand_state_key"]
        original = operand
        if operand["readback_state_key"] is None and own["lineage"]["kind"] == "readback":
            spec = self._scope["operands"][own["operand_id"]]
            parent = self._operands.get(spec["original_operand_id"])
            if parent is None or parent["ref"]["readback_state_key"] != own:
                raise ValueError("Readback comparison lacks actual original registration")
            original = parent["ref"]
        readback = original["readback_state_key"]
        if readback is None:
            return None
        a, b = original["operand_state_key"], readback
        if (b["lineage"]["kind"] != "readback" or b["lineage"]["original_registration_id"] != a["registration_id"] or
                b["lineage"]["exact_retained_input_brep_ref"] != a["raw_brep_ref"]):
            raise ValueError("Actual retained-input readback lineage mismatch")
        states = [self._section(key["native_state_ref"]) for key in (a, b)]
        raw = [self._store.read_blob(key["raw_brep_ref"]) for key in (a, b)]
        boundaries = []
        for key in (a, b):
            envelope = _closure_json(self._store.read_blob(key["native_state_ref"]["blob"]))
            boundary = envelope["boundary_facts"]
            if boundary is not None and boundary["stable_readback"] is not None:
                raise ValueError("Precommit boundary cannot assert a future readback")
            boundaries.append(boundary)
        result = {"serialized_bytes_identical": raw[0] == raw[1],
                  "native_readouts_equal": self._readout(states[0]) == self._readout(states[1]) and
                      _canonical(boundaries[0]) == _canonical(boundaries[1])}
        result["status"] = "nonsuspect" if all(result.values()) else "suspect"
        for ref in (original, operand):
            representation = ref["representation"]
            if any(_canonical(representation[k]) != _canonical(v) for k, v in result.items()):
                raise ValueError("Readback flags disagree with actual retained comparison evidence")
        return result

    def _proof_rule(self, proof, observation):
        _obs_native_closed(proof, ("schema_version", "proof_rule", "source_proof_spec_ref", "binding", "fact_refs", "proof_ref_sha256"), "ProofRef")
        if type(proof["schema_version"]) is not int or proof["schema_version"] != 1:
            raise ValueError("Proof binding mismatch: schema")
        if proof["proof_ref_sha256"] != _obs_native_sha(_canonical({k: v for k, v in proof.items() if k != "proof_ref_sha256"})):
            raise ValueError("Proof binding mismatch: integrity digest")
        query = self._scope["queries"][observation["query_id"]]
        source = self._source_resolve(proof["source_proof_spec_ref"])
        if proof["source_proof_spec_ref"]["table"] != "proof_specs" or source["proof_spec_id"] not in query["proof_spec_ids"]:
            raise ValueError("Proof binding mismatch: source proof belongs to another query")
        expected_binding = self._proof_binding(observation)
        _obs_native_proof_binding_record(proof["binding"])
        if _canonical(proof["binding"]) != _canonical(expected_binding):
            raise ValueError("Proof binding mismatch: ordered operand/frame/phase/direction/lineage/receipt")
        if (source["query_id"] != query["query_id"] or source["allowed_mode"] != "qualification" or
                source["operation"] != query["operation"] or source["direction"] != query["direction"] or
                source["query_role"] != query["query_role"] or source["ordered_operand_ids"] != query["ordered_operand_ids"] or
                source["frame_key"] != self._scope["frames"][query["frame_id"]] or
                source["phase_key"] != query["phase"] or source["proof_rule"] != proof["proof_rule"]):
            raise ValueError("Proof binding mismatch: authenticated source rule")
        a, b = observation["argument_ref"], observation["tool_ref"]
        self._operand_resolve(a); self._operand_resolve(b)
        params = source["parameters"]
        facts = proof["fact_refs"]
        if proof["proof_rule"] == "strict_axis_separation_v1":
            expected_facts = {"argument_bounds_state_ref": a["fact_refs"]["bounds_state_ref"],
                              "tool_bounds_state_ref": b["fact_refs"]["bounds_state_ref"]}
            if facts != expected_facts or any(v is None for v in facts.values()):
                raise ValueError("Proof binding mismatch: separation facts")
            states = [self._section(facts[k]) for k in ("argument_bounds_state_ref", "tool_bounds_state_ref")]
            axis = "XYZ".index(params["axis"])
            padding = Fraction(self._scope["padding"][params["padding_scope_ref"]]["axis_padding_mm"][axis])
            if params["order"] == "tool_before_argument":
                states.reverse()
            # Native Add_s conservative enclosures include entity tolerances.
            # Exact rational conversion cannot round a nonpositive gap upward.
            gap = (Fraction.from_float(states[1]["bounds_mm"][0][axis]) -
                   Fraction.from_float(states[0]["bounds_mm"][1][axis]) - 2 * padding)
            if gap <= 0:
                raise ValueError("Proof binding mismatch: no strict actual native enclosing gap")
        elif proof["proof_rule"] == "box_containment_v1":
            expected_facts = {"argument_box_conformance_ref": a["fact_refs"]["box_conformance_ref"],
                              "tool_box_conformance_ref": b["fact_refs"]["box_conformance_ref"]}
            if facts != expected_facts:
                raise ValueError("Proof binding mismatch: whole-box facts")
            conformance = [self._conformance(facts[k], operand) for k, operand in
                       (("argument_box_conformance_ref", a), ("tool_box_conformance_ref", b))]
            recipes = [item[0] for item in conformance]
            if (params["inclusive"] is not True or recipes[0] != self._source_resolve(params["argument_recipe_ref"]) or
                    recipes[1] != self._source_resolve(params["tool_recipe_ref"]) or
                    recipes[0]["frame_id"] != recipes[1]["frame_id"]):
                raise ValueError("Proof binding mismatch: source recipe/frame")
            intervals = [self._actual_box_intervals(item[1]) for item in conformance]
            if not all(intervals[1][k][0] <= intervals[0][k][0] and intervals[0][k][1] <= intervals[1][k][1]
                       for k in range(3)):
                raise ValueError("Proof predicate unproven: exact retained native box is not contained")
        elif proof["proof_rule"] == "same_registered_instance_v1":
            expected_facts = {"argument_native_state_ref": a["fact_refs"]["native_state_ref"],
                              "tool_native_state_ref": b["fact_refs"]["native_state_ref"]}
            if (facts != expected_facts or params["required_same_registration"] is not True or
                    a["operand_state_key"] != b["operand_state_key"] or
                    self._operands[query["ordered_operand_ids"][0]]["shape"] is not
                    self._operands[query["ordered_operand_ids"][1]]["shape"]):
                raise ValueError("Proof binding mismatch: not the same actual registered instance")
            self._section(facts["argument_native_state_ref"])
        else:
            raise ValueError("Proof binding mismatch: unsupported rule")
        return True

    def _observation_resolve(self, observation):
        if type(observation) is not dict:
            raise ValueError("Malformed observation reference")
        actual = self._observations.get(observation.get("query_id"))
        if actual is None or _canonical(actual) != _canonical(observation):
            raise ValueError("Observation/state/reference binding mismatch")
        self._source_resolve(observation["source_query_ref"])
        self._store.read_blob(observation["producer_receipt_ref"])
        self._operand_resolve(observation["argument_ref"])
        self._operand_resolve(observation["tool_ref"])
        for ref in observation["before_state_refs"] + observation["after_state_refs"]:
            if ref is not None:
                self._section(ref)
        if observation["result_ref"] is not None:
            self._operand_resolve(observation["result_ref"])
        for name in ("boolean_state_ref", "diagnostics_ref", "failure_ref"):
            if observation[name] is not None:
                self._store.read_blob(observation[name])
        if observation["storage_committed"] and self._receipt(observation["query_id"]) != observation["operation_receipt_ref"]:
            raise ValueError("Actual committed operation receipt changed")
        return actual

    def _readback_ok(self, operand):
        evidence = self._readback_evidence(operand)
        return evidence is not None and evidence["status"] == "nonsuspect"

    def _decision(self, query_id, proofs):
        observation = self._observations.get(query_id)
        row = {"query_id": query_id, "observation_id": None, "status": "incomplete",
               "classification": None, "signed_volume_mm3": None, "reason_codes": [],
               "operation_receipt_ref": None, "dependency_receipts": [], "proof_results": [],
               "observation_refs": {"boolean_state_ref": None, "diagnostics_ref": None,
                                    "result_state_key": None, "readback_state_key": None}}
        if observation is None:
            row["reason_codes"] = ["MISSING_DEPENDENCY"]
            return row
        self._observation_resolve(observation)
        row.update(observation_id=observation["observation_id"], operation_receipt_ref=observation["operation_receipt_ref"])
        row["observation_refs"].update(boolean_state_ref=observation["boolean_state_ref"], diagnostics_ref=observation["diagnostics_ref"])
        if observation["status"] != "recorded-clean" or not observation["storage_committed"]:
            row.update(status="failed", reason_codes=["NATIVE_FAILURE"])
            return row
        result = observation["result_ref"]
        if result is None:
            row.update(status="failed", reason_codes=["NATIVE_FAILURE"])
            return row
        state = self._section(result["operand_state_key"]["native_state_ref"])
        row["classification"] = state["classification"]
        row["observation_refs"].update(result_state_key=result["operand_state_key"], readback_state_key=result["readback_state_key"])
        own_proofs = [p for p in proofs if p["binding"]["query_id"] == query_id]
        expected_ids = self._scope["queries"][query_id]["proof_spec_ids"]
        if {p["source_proof_spec_ref"]["record_id"] for p in own_proofs} != set(expected_ids):
            row["reason_codes"].append("MISSING_PROOF")
        for proof in own_proofs:
            self._proof_rule(proof, observation)
            row["proof_results"].append({"proof_ref": deepcopy(proof), "valid": True, "reason_codes": []})
        if state["classification"] == "boundary-only" or self._scope["queries"][query_id]["query_role"] == "boundary-control-common":
            row["reason_codes"].append("UNSUPPORTED_CONTACT_PROOF")
        if state["classification"] == "valid-empty-material" and not own_proofs:
            row["reason_codes"].append("MISSING_PROOF")
        children = observation["required_query_ids"]
        for child in children:
            child_observation = self._observations.get(child)
            if child_observation is None or child_observation["status"] != "recorded-clean" or not child_observation["storage_committed"]:
                row["reason_codes"].append("MISSING_DEPENDENCY")
                continue
            child_row = self._decision(child, proofs)
            row["dependency_receipts"].append(self._receipt(child))
            if child_row["status"] != "eligible" or child_row["signed_volume_mm3"] is None or not 0 <= child_row["signed_volume_mm3"] <= _EPS_MM3:
                row["reason_codes"].append("UNQUALIFIED_READBACK")
        if not self._readback_ok(result) and not children:
            row["reason_codes"].append("UNQUALIFIED_READBACK")
        for operand in (observation["argument_ref"], observation["tool_ref"]):
            if not self._readback_ok(operand):
                operand_id = operand["operand_state_key"]["operand_id"]
                operand_spec = self._scope["operands"][operand_id]
                parent_id = operand_spec["parent_query_id"]
                parent = self._observations.get(parent_id)
                # The expressly scoped directed comparison may examine its
                # committed-clean parent's suspect original/readback states.
                # Demanding their final equivalence first would be circular.
                conditional = (operand_spec["required_material"] == "conditional-readback" and
                    parent is not None and parent["status"] == "recorded-clean" and parent["storage_committed"] and
                    query_id in parent["required_query_ids"] and
                    self._scope["queries"][parent_id]["group_id"] == self._scope["queries"][query_id]["group_id"])
                if not conditional:
                    row["reason_codes"].append("UNQUALIFIED_READBACK")
        for dependency in self._scope["queries"][query_id]["dependencies"]:
            parent = self._observations.get(dependency["query_id"])
            if parent is None or parent["status"] != "recorded-clean" or not parent["storage_committed"]:
                row["reason_codes"].append("MISSING_DEPENDENCY")
            else:
                receipt = self._receipt(dependency["query_id"])
                if receipt not in row["dependency_receipts"]:
                    row["dependency_receipts"].append(receipt)
                if dependency["minimum"] == "measurement-eligible" and self._measurements.get(dependency["query_id"], {}).get("status") != "eligible":
                    row["reason_codes"].append("MISSING_DEPENDENCY")
        row["reason_codes"] = sorted(set(row["reason_codes"]))
        if not row["reason_codes"]:
            volume = state["signed_volume_mm3"]
            if type(volume) not in (int, float) or not math.isfinite(volume) or volume < 0:
                row.update(status="failed", reason_codes=["NATIVE_FAILURE"])
            else:
                row.update(status="eligible", signed_volume_mm3=volume)
        return row

    def qualify_volume(self, observation_ref, proof_refs):
        """Resolve retained facts/receipts only. This method makes no native calls."""
        observation = self._observation_resolve(observation_ref)
        if type(proof_refs) not in (list, tuple) or len(proof_refs) > 16:
            raise ValueError("Proof binding mismatch: expected at most sixteen proof references")
        query = self._scope["queries"][observation["query_id"]]
        group = self._scope["groups"][query["group_id"]]
        allowed = set(group["query_ids"])
        supplied = []
        for proof in proof_refs:
            try:
                if type(proof) is not dict or type(proof.get("binding")) is not dict:
                    raise ValueError("malformed proof reference")
                owner_id = proof["binding"].get("query_id")
                if owner_id not in allowed or owner_id not in self._observations:
                    raise ValueError("proof belongs to another observation group")
                owner = self._observations[owner_id]
                expected = owner["proof_refs"]
                if proof not in expected:
                    raise ValueError("proof differs from retained deterministic candidate")
                self._proof_rule(proof, owner)
                if proof in supplied:
                    raise ValueError("duplicate proof reference")
                supplied.append(deepcopy(proof))
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError("Proof binding mismatch: " + str(exc)) from exc
        row = self._decision(query["query_id"], supplied)
        main = self._observations.get(group["primary_query_id"])
        required = [] if main is None else main["required_query_ids"]
        group_closed = main is not None and all(q in self._observations for q in required)
        if query["query_id"] != group["primary_query_id"] and not group_closed:
            row.update(status="incomplete", signed_volume_mm3=None,
                       reason_codes=sorted(set([*row["reason_codes"], "GROUP_NOT_CLOSED"])))
        summary_ref = self._summaries.get(group["group_id"])
        if group_closed and row["status"] == "eligible" and summary_ref is None:
            rows = []
            for q in group["query_ids"]:
                if q != group["primary_query_id"] and q not in required:
                    absent = self._decision(q, supplied)
                    absent.update(status="not-required", reason_codes=[], signed_volume_mm3=None)
                    rows.append(absent)
                else:
                    rows.append(self._decision(q, supplied))
            if all(r["status"] in ("eligible", "not-required") for r in rows):
                summary = {**self._base("pv071-observer-group-summary"), "group_id": group["group_id"],
                           "observer_scope_sha256": self._scope_sha, "producer_receipt_ref": self._producer_ref,
                           "native_case_completion": False, "rows": rows}
                self._prepared(_canonical(summary), 65536, 131072)
                summary_ref = self._store.append_summary("C03", summary)
                self._summaries[group["group_id"]] = summary_ref
            else:
                row.update(status="incomplete", signed_volume_mm3=None,
                           reason_codes=sorted(set([*row["reason_codes"], "GROUP_NOT_CLOSED"])))
        if row["status"] == "eligible" and summary_ref is None:
            row.update(status="incomplete", signed_volume_mm3=None,
                       reason_codes=sorted(set([*row["reason_codes"], "GROUP_NOT_CLOSED"])))
        if summary_ref is not None:
            self._store.read_blob(summary_ref)
        measurement = {**self._base("pv071-measurement-ref"), "observation_id": observation["observation_id"],
                       "query_id": query["query_id"], "status": row["status"], "classification": row["classification"],
                       "signed_volume_mm3": row["signed_volume_mm3"], "reason_codes": row["reason_codes"],
                       "scope": self._source("queries", query["query_id"]),
                       "operation_receipt_ref": row["operation_receipt_ref"],
                       "dependency_receipts": row["dependency_receipts"],
                       "proof_ref_sha256s": sorted({p["proof_ref_sha256"] for p in supplied}),
                       "summary_ref": summary_ref if row["status"] == "eligible" else None}
        if len(_canonical(measurement)) > 65536:
            raise _obs_native_fail("qualification", "Measurement reference exceeds closed wire cap", observation)
        self._measurements[query["query_id"]] = deepcopy(measurement)
        return deepcopy(measurement)
