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
