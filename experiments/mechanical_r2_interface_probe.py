"""Bounded native diagnostics for the recorded 056 interfaces and panel."""
import argparse
from collections import Counter
from contextlib import contextmanager
import gzip
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PRODUCER = "ec3613b07d71b56f0af1f5e352ff44840919b4ca"
PACKET = "3c6a9e56c2b2158010849db401d04a96ad3782e5"
RUN = "results/mechanical-r2/056-run-01"
FREEZE = "configs/mechanical-r2/system-placement-056-freeze.json"
FREEZE_HASH = "639919f1a41ae89abcbb000d000f21ed815f01c41d20ba7abfe77813c0c4e4e0"
PANEL_SOURCE = "configs/solar/source-cad/P126_3D.stp"
PANEL_HASH = "a6aee577dab9c66c5f679ad6f324bc2c45dc0b6d53e6f80dd59b7176f5d505b9"
PACKET_HASHES = {
    "runtime.json": "f65582e0dcd027c1f98ffd597db8e346323d01063d02659c55f0cfc451fdc033",
    "native-properties.json": "d0bcf0543f92a4d415f8960fc6a01fef0f9e0a1a791f815ae230b0f693ccb402",
    "design.json": "9fa98b2ddb1a23d902db9586552d776d8ca4072fb6f6261acdc574f2203a4d31",
    "cases/nominal-selected.json": "c9ba2e5c2bf99d5c521ea6fac005f81ecd91c8cc2c27996963c9a39079e56a0d",
    "assembly.step.gz": "934c477b6d8e389f20c53a34e833232520a261c5cc9b72c8fcc90369a52d3599",
    "units/roof.step.gz": "7b2f542e99228a7e4c8c413fcd9095df897f354637c98cd21a99046a9e0279d9",
}
PAIR_TOL = 1e-6
WITNESS_TOL = 1e-7
PAIRS = (
    ("persistent-jacket", ("harness/cut-118", 3), ("tack/cut-118-2", 0)),
    ("persistent-parent", ("frame/deck-2", 0), ("tack/cut-156-0", 0)),
    ("two-sector-parent", ("J1524/J1524-tray", 0), ("tack/cut-023-2", 0)),
    ("recorded-own-jacket-control", ("harness/cut-023", 6), ("tack/cut-023-2", 0)),
)
SCOPE = dict(scope="056 component and exchange diagnostics for planned 057",
             eligible_final_verdict=False, schema_version=1)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require_digest(data, expected, label):
    actual = digest(data)
    if actual != expected:
        raise ValueError(f"{label}: SHA-256 {actual} differs from {expected}")
    return actual


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def recorded_pair(report, first, second):
    rows = [row for key in ("errors", "native_pairs") for row in report[key]
            if {tuple(item) for item in row["pair"]} == {first, second}]
    if len(rows) != 1:
        raise ValueError(f"Expected exactly one recorded pair: {first}, {second}, found {len(rows)}")
    return rows[0]


def good_properties(p):
    return bool(p and p.get("valid") and p["volume_mm3"] > 0
                and all(math.isfinite(x) for x in
                        [p["volume_mm3"], *p["com_mm"], *p["bounds_mm"][0], *p["bounds_mm"][1]]))


def residual(a, b):
    return dict(com_mm=math.dist(a["com_mm"], b["com_mm"]),
                bounds_mm=[math.dist(x, y) for x, y in zip(a["bounds_mm"], b["bounds_mm"])],
                volume_mm3=abs(a["volume_mm3"] - b["volume_mm3"]))


def strict_edge(a, b):
    if not good_properties(a) or not good_properties(b):
        return False
    delta = residual(a, b)
    return (delta["com_mm"] < 1e-4 and all(x < .002 for x in delta["bounds_mm"])
            and math.isclose(a["volume_mm3"], b["volume_mm3"], abs_tol=1e-6, rel_tol=2e-6))


def correspondence(left, right):
    """Treat list positions as independent occurrences, including shared native shapes."""
    edges = [[j for j, b in enumerate(right) if strict_edge(a, b)] for a in left]
    owners = {}

    def augment(i, visited):
        for j in edges[i]:
            if j in visited:
                continue
            visited.add(j)
            if j not in owners or augment(owners[j], visited):
                owners[j] = i
                return True
        return False

    for i in range(len(left)):
        augment(i, set())
    assignment = [None] * len(left)
    for j, i in owners.items():
        assignment[i] = j
    return dict(edges=edges, assignment=assignment, matched=len(owners),
                perfect=bool(left) and len(owners) == len(left) == len(right),
                unmatched_left=[i for i, j in enumerate(assignment) if j is None],
                unmatched_right=[j for j in range(len(right)) if j not in owners])


def copy_verified(a, b, is_partner):
    if is_partner or not good_properties(a) or not good_properties(b):
        return False
    delta = residual(a, b)
    return (delta["com_mm"] <= 1e-8 and max(delta["bounds_mm"]) <= 1e-8
            and delta["volume_mm3"] <= WITNESS_TOL)


def common_volume(valid, volume, cap, unchanged, known_empty):
    if not (valid and unchanged and math.isfinite(cap) and cap > 0):
        return None
    if volume is None or not math.isfinite(volume) or not 0 <= volume <= cap + PAIR_TOL:
        return None
    return volume if volume > 0 or known_empty else None


class Inputs:
    def __init__(self, git):
        self.git = git
        self.env = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
        self.hashes = {}

    def command(self, *arguments):
        return subprocess.check_output([self.git, *arguments], cwd=ROOT, env=self.env)

    def blob(self, rev, path, expected):
        data = self.command("cat-file", "blob", f"{rev}:{path}")
        self.hashes[f"{rev}:{path}"] = require_digest(data, expected, path)
        return data

    def packet(self, path):
        return self.blob(PACKET, f"{RUN}/{path}", PACKET_HASHES[path])

    def verify(self):
        for rev in (PRODUCER, PACKET):
            if self.command("rev-parse", f"{rev}^{{commit}}").decode().strip() != rev:
                raise ValueError(f"Incorrect Git commit {rev}")
        runtime = json.loads(self.packet("runtime.json"))
        if (runtime["source_commit"], runtime["run_id"], runtime["stage_id"]) != (
                PRODUCER, "056-run-01", "mechanical-checkpointed-system-056"):
            raise ValueError("Recorded producer identity mismatch")
        design = json.loads(self.blob(PRODUCER, FREEZE, FREEZE_HASH))
        require_digest(canonical(design), runtime["frozen_descriptor_canonical_sha256"],
                       "canonical frozen descriptor")
        if canonical(design) != canonical(json.loads(self.packet("design.json"))):
            raise ValueError("Packet design differs from frozen producer descriptor")
        source = {item["path"]: item["sha256"] for item in runtime["inputs"]}
        if len(source) != len(runtime["inputs"]):
            raise ValueError("Duplicate runtime input paths")
        panel = design["exterior"]["panel_spec"]
        if dict(path=PANEL_SOURCE, sha256=PANEL_HASH) != {k: panel[k] for k in ("path", "sha256")} or (
                source[PANEL_SOURCE] != PANEL_HASH):
            raise ValueError("Panel supplier geometry identity mismatch")
        # The reused helpers resolve their imports and supplier asset through this checkout.
        geometry = {path for path in source if path.startswith("experiments/")} | {PANEL_SOURCE}
        for path in sorted(geometry):
            self.blob(PRODUCER, path, source[path])
            require_digest((ROOT / path).read_bytes(), source[path], f"executing {path}")
        report = json.loads(self.packet("cases/nominal-selected.json"))
        if report["reimport"]["missing"] != [["exterior/panel", 26]] or len(report["reimport"]["extra"]) != 1:
            raise ValueError("Recorded panel counterpart population differs")
        packet_properties = json.loads(self.packet("native-properties.json"))["instances"]
        required_labels = {"exterior/panel", *(label for _, first, second in PAIRS
                                                for label, _ in (first, second))}
        if any(not good_properties(packet_properties.get(label)) for label in required_labels):
            raise ValueError("Recorded native instance properties missing or invalid")
        for position, (_, first, second) in enumerate(PAIRS):
            native = recorded_pair(report["pairs"], first, second)
            imported = recorded_pair(report["reimport"]["pair_report"], first, second)
            expected_errors = [(True, True), (True, True), (True, False), (False, False)]
            if ("error" in native, "error" in imported) != expected_errors[position]:
                raise ValueError(f"Unexpected recorded interface status: {first}, {second}")
            seat_for(design, first, second)
        return design, report, runtime, packet_properties

    @contextmanager
    def step(self, path, out):
        compressed = self.packet(path)
        retained = out / path.replace("/", "-")
        with retained.open("xb") as file:
            file.write(compressed)
        data = gzip.decompress(compressed)
        labels = {label.encode() for _, first, second in PAIRS for label, _ in (first, second)}
        labels.add(b"exterior/panel")
        products = [dict(entity=int(match[1]), name=match[2].decode())
                    for match in re.finditer(rb"#(\d+)\s*=\s*PRODUCT\('([^']*)'", data)
                    if match[2] in labels]
        evidence = dict(sha256=digest(data), uncompressed_size_bytes=len(data),
                        compressed_sha256=digest(compressed), compressed_artifact=retained.name,
                        solid_declarations=data.count(b"MANIFOLD_SOLID_BREP("),
                        named_step_products=products)
        with TemporaryDirectory(prefix="057-step-", dir=os.environ.get("TMPDIR") or None) as directory:
            target = Path(directory) / retained.name.removesuffix(".gz")
            with target.open("xb") as file:
                file.write(data)
            del data
            yield target, evidence


def seat_for(design, first, second):
    records = design["instances"]
    tack = records[second[0]]
    tree = design["routing"]["retention"]["trees"][tack["retainer"]]
    parent = records[tree["anchor"]]
    guides = [g for g in parent["integral_guides"] if g["id"] == tack["retainer"]]
    seats = [s for g in guides for s in g["wire_seats"]
             if s["bond"] == second[0] and s["wire"] == tack["wire"]]
    if (tack["kind"] != "tack" or second[1] != 0 or len(seats) != 1
            or first[0] not in (tree["anchor"], tack["wire"])):
        raise ValueError(f"Ambiguous or foreign tack ownership: {first}, {second}")
    wire = records[tack["wire"]]
    if first[0] == tack["wire"] and not 0 <= first[1] < len(wire["path"]):
        raise ValueError("Jacket solid index is outside the source wire")
    if first[0] == tree["anchor"] and first[1] != 0:
        raise ValueError("Printed parent must select solid 0")
    return parent, wire, seats[0]


def error(exc):
    return f"{type(exc).__name__}: {exc}"


def attempt(function):
    try:
        return function()
    except Exception as exc:
        return {"error": error(exc)}


def safe(value):
    if isinstance(value, dict):
        return {key: safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def save(out, name, payload):
    with (out / name).open("x") as file:
        json.dump(safe({**SCOPE, **payload}), file, allow_nan=False, indent=2)
        file.write("\n")


def occurrence_state(wrapped):
    loc = wrapped.Location().Transformation()
    return dict(shape_type=wrapped.ShapeType().name, orientation=str(wrapped.Orientation()),
                transform=[[loc.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])


def native_occurrences(wrapped, path=()):
    from OCP.TopoDS import TopoDS_Iterator

    yield path, wrapped
    iterator = TopoDS_Iterator(wrapped, True, True)
    index = 0
    while iterator.More():
        yield from native_occurrences(iterator.Value(), (*path, index))
        iterator.Next()
        index += 1


def inspect_shape(shape):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
    from OCP.TopoDS import TopoDS
    from experiments import mechanical_r2_system_cad as cad
    from experiments import mechanical_r2_routing_support as support

    wrapped = shape.wrapped
    checker = BRepCheck_Analyzer(wrapped)
    observations = []
    for path, child in native_occurrences(wrapped):
        node = dict(path=path, **occurrence_state(child))
        node["brepcheck"] = attempt(lambda: [str(status) for status in checker.Result(child).Status()])
        kind = child.ShapeType()
        if kind in (TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX):
            node["raw_tolerance_mm"] = attempt(lambda: float(child.TShape().Tolerance()))
        if kind == TopAbs_FACE:
            face = TopoDS.Face_s(child)
            node["surface"] = attempt(lambda: str(BRepAdaptor_Surface(face).GetType()))
            node["seam_occurrences"] = attempt(lambda: [
                edge_path for edge_path, edge in native_occurrences(face)
                if edge.ShapeType() == TopAbs_EDGE and BRep_Tool.IsClosed_s(TopoDS.Edge_s(edge), face)
            ])
        observations.append(node)
    valid = bool(checker.IsValid())
    return dict(valid=valid, properties=attempt(lambda: cad.properties(shape)) if valid else None,
                fingerprint=attempt(lambda: support.state(shape)[0]),
                shape_counts=dict(Counter(row["shape_type"] for row in observations)),
                subshapes=observations)


def observe_common(first, second, *, known_empty=False, retained=None):
    import build123d as b
    from experiments import mechanical_r2_boolean as bo
    from experiments import mechanical_r2_routing_support as support

    result = dict(gross_mm3=None, exceeds_pair_threshold=None, errors=[])
    before = result["before"] = [attempt(lambda: inspect_shape(s)) for s in (first, second)]
    state_before = [attempt(lambda: support.state(s)) for s in (first, second)]
    common = None
    try:
        operands = [item.get("properties") for item in before]
        if not all(good_properties(p) and s.solids() for p, s in zip(operands, (first, second))):
            raise ValueError("Operand missing, invalid or nonvolumetric")
        cap = min(p["volume_mm3"] for p in operands)
        common = b.Compound.cast(bo.raw("common", first, second))
        if retained is not None:
            retained.append(common)
        result["raw"] = inspect_shape(common)
        raw = result["raw"]
        dimensions = {"TopAbs_VERTEX": 0, "TopAbs_EDGE": 1, "TopAbs_FACE": 2, "TopAbs_SOLID": 3}
        result["raw_dimension"] = max((dimensions.get(kind, -1) for kind in
                                       raw["shape_counts"]), default=-1)
        result["raw_result_type"] = str(common.wrapped.ShapeType())
        if not raw["valid"]:
            raise ValueError("Invalid raw OCCT Common")
        # A valid topological contact can have lower dimension. An empty
        # result only qualifies as zero for the analytically known controls.
        zero_known = known_empty or (0 <= result["raw_dimension"] < 3)
        measured = (float(common.volume) if common.solids() else 0.0) if raw["valid"] else None
        if common.solids() and measured == 0:
            raise ValueError("Common has solid topology with zero volume")
    except Exception as exc:
        result["errors"].append(error(exc))
    finally:
        state_after = [attempt(lambda: support.state(s)) for s in (first, second)]
        result["after"] = [attempt(lambda: inspect_shape(s)) for s in (first, second)]
        result["operands_unchanged"] = [
            not isinstance(a, dict) and a == b and x == y
            for a, b, x, y in zip(state_before, state_after, before, result["after"])
        ]
    if not all(result["operands_unchanged"]):
        result["errors"].append("Operand state changed or could not be verified")
    if not result["errors"]:
        volume = common_volume(True, measured, cap, True, zero_known)
        result["gross_mm3"] = volume
        if volume is None:
            result["errors"].append("Unbounded volume or empty result without certified separation/contact")
        else:
            result["exceeds_pair_threshold"] = volume > PAIR_TOL
    return result


def source_solid(design, first, second, cache):
    from experiments import mechanical_r2_routing as routing
    from experiments import mechanical_r2_routing_support as support

    parent, wire, seat = seat_for(design, first, second)
    if first[0] == wire["id"]:
        if first[0] not in cache:
            cache[first[0]] = routing.tube(wire)
        owning_shape = cache[first[0]]
    else:
        if first[0] not in cache:
            local = support.local_parent(parent)
            world, _ = support.locate(local, support.pose(parent["xyz"]), parent["xyz"])
            world.retention_ribs = local.retention_ribs
            cache[first[0]] = world
        owning_shape = cache[first[0]]
    tack, placement = support.placed_tack(wire, seat["at"], parent["xyz"])
    if len(tack.solids()) != 1:
        raise ValueError("Recorded tack does not reconstruct as one solid")
    owning_solid = owning_shape.solids()[first[1]]
    if first[0] == wire["id"]:
        witness = attempt(lambda: support.jacket_engaged(owning_shape, wire, seat["at"], detail=True))
    else:
        post = owning_shape.retention_ribs[design["instances"][second[0]]["retainer"]]
        witness = attempt(lambda: support.section_retained(post, wire, seat["at"], offset=parent["xyz"]))
    return (owning_solid, tack.solids()[0]), dict(
        source_owner=parent["id"], source_wire=wire["id"], source_seat=seat,
        source_sectors=len(design["instances"][second[0]]["path"]),
        owning_solid_count=len(owning_shape.solids()), tack_placement=placement,
        separate_witness=witness)


def verified_copies(operands, evidence):
    import build123d as b
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from experiments import mechanical_r2_system_cad as cad
    from experiments import mechanical_r2_routing_support as support

    copied = []
    for operand in operands:
        before = support.state(operand)
        copy = b.Compound.cast(BRepBuilderAPI_Copy(operand.wrapped, True, False).Shape())
        partner = copy.wrapped.IsPartner(operand.wrapped)
        before_properties, copy_properties = cad.properties(operand), cad.properties(copy)
        unchanged = before == support.state(operand)
        verified = copy_verified(before_properties, copy_properties, partner) and unchanged
        evidence.append(dict(is_partner=partner, original_unchanged=unchanged, verified=verified,
                             residual=residual(before_properties, copy_properties)))
        if not verified:
            raise ValueError("Independent copy identity or property check failed")
        copied.append(copy)
    return copied


def variants(operands, order, parent_window):
    from experiments import mechanical_r2_routing_support as support
    from experiments import mechanical_r2_system_cad as cad

    def query(items):
        return observe_common(*(items[index] for index in order))

    results = dict(installed_global=attempt(lambda: query(operands)), copy_verification=[])
    results["verified_copy_global"] = attempt(
        lambda: query(verified_copies(operands, results["copy_verification"])))

    def query_local():
        delta = [-x for x in cad.properties(operands[1])["com_mm"]]
        loc = support.pose(delta)
        placed = []
        checks = results["pair_local_verification"] = []
        for operand in operands:
            moved, check = support.locate(operand, loc, delta)
            placed.append(moved)
            checks.append(check)
        return query(placed)

    results["pair_local"] = attempt(query_local)
    if parent_window:
        def query_window():
            bound = cad.pair_window(cad.bounds(operands[1]))
            if bound[1][0] - bound[0][0] > 128:
                raise ValueError("Producer window width exceeds 128 mm")
            window = cad.cad.native(cad.sweep_window(bound))
            retained = []
            clipped_observation = results["parent_window_auxiliary"] = observe_common(
                operands[0], window, retained=retained)
            results["parent_window_bounds_mm"] = bound
            results["parent_window_pad_mm"] = .01
            if clipped_observation["gross_mm3"] is None:
                raise ValueError("Auxiliary parent window did not yield eligible volume")
            return query((retained[0], operands[1]))
        results["parent_window"] = attempt(query_window)
    return results


def controls():
    import build123d as b

    # A small face yields sub-threshold volumes at penetration depths
    # larger than the native boundary tolerances.
    specs = (("disjoint", -.01, 0), ("touching", 0, 0),
             ("positive_below_pair_gate", .00005, 5e-7),
             ("positive_above_pair_gate", .0002, 2e-6))
    rows = {}
    for name, penetration, expected in specs:
        def control():
            left = b.Box(1, .1, .1)
            right = b.Box(1, .1, .1).translate((1 - penetration, 0, 0))
            result = observe_common(left, right, known_empty=(expected == 0))
            measured = result["gross_mm3"]
            return dict(expected_mm3=expected, observed=result, agrees=(
                measured is not None and math.isclose(measured, expected, abs_tol=1e-9)
                and result["exceeds_pair_threshold"] == (expected > PAIR_TOL)))
        rows[name] = attempt(control)
    return rows


def label_tree(shape, ancestors=()):
    path = (*ancestors, getattr(shape, "label", ""))
    yield path, shape
    for child in (getattr(shape, "children", None) or ()):
        yield from label_tree(child, path)


def named_shape(loaded, expected):
    # build123d's STEP importer surfaces XCAF labels on scene nodes.
    # Accept only a unique exact label or its slash-separated spelling
    # normalized to underscores by the reader.
    labels = {expected, expected.replace("/", "_")}
    hits = [(path, shape) for path, shape in label_tree(loaded) if path[-1] in labels]
    if len(hits) != 1:
        raise ValueError(f"Expected one STEP occurrence named {expected}; found {len(hits)}")
    return hits[0]


def solid_occurrences(shape):
    import build123d as b
    from OCP.TopAbs import TopAbs_SOLID

    for path, wrapped in native_occurrences(shape.wrapped):
        if wrapped.ShapeType() == TopAbs_SOLID:
            yield path, b.Solid.cast(wrapped)


def identity(shape, other):
    return dict(is_same=shape.wrapped.IsSame(other.wrapped),
                is_partner=shape.wrapped.IsPartner(other.wrapped),
                is_equal=shape.wrapped.IsEqual(other.wrapped))


def occurrence_names(shape, solid):
    return [path for path, other in label_tree(shape) if len(other.solids()) == 1
            and other.solids()[0].wrapped.IsSame(solid.wrapped)]


def table(shape):
    from experiments import mechanical_r2_system_cad as cad

    occurrences = list(solid_occurrences(shape))
    deduplicated = list(shape.solids())
    direct = []
    for path, solid in occurrences:
        indexed = [dict(index=i, **identity(solid, other)) for i, other in enumerate(deduplicated)
                   if solid.wrapped.IsPartner(other.wrapped)]
        direct.append(dict(path=path, label=getattr(solid, "label", ""),
                           **occurrence_state(solid.wrapped),
                           properties=attempt(lambda: cad.properties(solid)),
                           traversal_identities=indexed))
    labels = list(label_tree(shape))
    singleton_labels = [(path, solids[0]) for path, node in labels
                        if path[-1] and len(solids := node.solids()) == 1]
    for (_, solid), row in zip(occurrences, direct, strict=True):
        row["retained_label_paths"] = [path for path, other in singleton_labels
                                       if solid.wrapped.IsSame(other.wrapped)]
    return dict(occurrence_count=len(occurrences), traversal_count=len(deduplicated),
                occurrences=direct, label_paths=[path for path, _ in labels])


def with_residuals(expected, observed):
    match = correspondence(expected, observed)
    match["residuals"] = [[residual(a, b) if good_properties(a) and good_properties(b) else None
                           for b in observed] for a in expected]
    return match


def capture_panel_pose(producer, *arguments):
    """Capture objects from the pinned producer's own import and pose call."""
    trace = {}
    previous = sys.getprofile()
    if previous is not None:
        raise RuntimeError("Panel pose capture requires an unprofiled thread")

    def capture(frame, event, result):
        if event == "return" and frame.f_code is producer.__code__ and result is not None:
            trace.update({name: frame.f_locals[name]
                          for name in ("source", "solids", "oriented", "moved", "offset")})

    sys.setprofile(capture)
    try:
        built = producer(*arguments)
    finally:
        sys.setprofile(previous)
    if not trace:
        raise ValueError("Producer source and pose objects were not captured")
    return built, trace


def unique_occurrence(target, occurrences):
    candidates = []
    for path, shape in occurrences:
        link = identity(target, shape)
        if link["is_partner"]:
            candidates.append(dict(path=path, **link))
    exact = [item["path"] for item in candidates if item["is_equal"]]
    return dict(candidates=candidates, resolved_path=exact[0] if len(exact) == 1 else None)


def panel_matcher_trace(junction, matcher_rows, recorded_key, link):
    matcher_trace = unique_occurrence(junction, matcher_rows.items())
    actual_key = matcher_trace["resolved_path"]
    exact_junction = (link["source"]["resolved_path"] is not None
                      and link["posed"]["resolved_path"] is not None
                      and link["producer_return_identity"]["is_equal"])
    return dict(expected_rows=list(matcher_rows), junction=matcher_trace,
                exact_producer_occurrence=exact_junction, recorded_missing_row=recorded_key,
                verified_reconstructed_row=actual_key if exact_junction and actual_key == recorded_key else None,
                historical_child_identity=None)


def panel_source(design, out, report, packet_properties):
    import build123d as b
    from experiments import mechanical_r2_system_cad as cad
    from experiments import solar_revision as solar

    exterior = design["exterior"]
    spec = exterior["panel_spec"]
    built, trace = capture_panel_pose(solar.panel_body, spec, exterior["panel_front_z_mm"],
                                      exterior["panel_center_xy_mm"])
    retained = built["retained_indices"]
    source_index = spec["junction_index"]
    if retained != [*range(26), 32, 33] or source_index != 32:
        raise ValueError("Source panel membership differs from recorded 056")
    source = trace["source"]
    posed = built["shape"]
    junction = built["solids"][source_index]
    source_solids = list(solid_occurrences(source))
    posed_solids = list(solid_occurrences(posed))
    matcher_rows = cad.flatten({"exterior/panel": posed})

    def measure(solid):
        return attempt(lambda: cad.properties(solid))

    expected = [measure(solid) for _, solid in posed_solids]
    source_names = occurrence_names(source, trace["solids"][source_index])
    child_trace = {
        i: dict(source_index=i,
                source=unique_occurrence(trace["solids"][i], source_solids),
                source_properties=measure(trace["solids"][i]),
                oriented_properties=measure(trace["oriented"][i]),
                posed_properties=measure(trace["moved"][i]),
                source_state=occurrence_state(trace["solids"][i].wrapped),
                oriented_state=occurrence_state(trace["oriented"][i].wrapped),
                posed_state=occurrence_state(trace["moved"][i].wrapped),
                producer_return_identity=identity(trace["moved"][i], built["solids"][i]),
                posed=unique_occurrence(trace["moved"][i], posed_solids))
        for i in retained
    }
    matcher = panel_matcher_trace(junction, matcher_rows, tuple(report["reimport"]["missing"][0]),
                                  child_trace[source_index])
    panel_properties = measure(posed)
    matcher.update(recorded_panel_properties=packet_properties,
                   reconstructed_panel_properties=panel_properties,
                   recorded_panel_strict_edge=strict_edge(packet_properties, panel_properties),
                   recorded_panel_residual=residual(packet_properties, panel_properties)
                   if good_properties(panel_properties) else None)
    source_evidence = dict(
        representation="actual producer supplier import and panel-only pose",
        retained_source_indices=retained, junction_source_index=source_index,
        rotation_deg=spec["rotation_deg"], offset_mm=trace["offset"],
        source=attempt(lambda: table(source)), posed=attempt(lambda: table(posed)),
        native_child_trace=list(child_trace.values()),
        junction=dict(source=attempt(lambda: table(trace["solids"][source_index])),
                      posed=attempt(lambda: table(junction)),
                      supplier_label_paths=source_names,
                      supplier_junction_label_verified=any("JBox - 30 mm" in path for path in source_names),
                      exact_producer_occurrence=matcher["exact_producer_occurrence"]),
        matcher=matcher)
    save(out, "panel-source.json", source_evidence)

    def roundtrip(name, shape, reference):
        with TemporaryDirectory(prefix="057-coupon-", dir=os.environ.get("TMPDIR") or None) as directory:
            path = Path(directory) / name
            if not b.export_step(shape, path):
                raise ValueError(f"Component STEP export failed: {name}")
            data = path.read_bytes()
            compressed = gzip.compress(data, mtime=0)
            artifact = name + ".gz"
            with (out / artifact).open("xb") as file:
                file.write(compressed)
            observed = table(b.import_step(path))
        return dict(step_sha256=digest(data), compressed_sha256=digest(compressed),
                    compressed_artifact=artifact, imported=observed,
                    correspondence=with_residuals(
                        reference, [row["properties"] for row in observed["occurrences"]]))

    save(out, "panel-coupons.json", dict(
        representation="fresh panel-only STEP exchange",
        full_panel=attempt(lambda: roundtrip("posed-panel.step", posed, expected)),
        junction_only=attempt(lambda: roundtrip("posed-junction.step", junction, [measure(junction)]))
        if matcher["exact_producer_occurrence"] else None))
    return dict(occurrence_paths=[path for path, _ in posed_solids], properties=expected,
                matcher=matcher)


def exchange_panel(loaded, expected, report):
    path, panel = named_shape(loaded, "exterior/panel")
    observed = table(panel)
    properties = [row["properties"] for row in observed["occurrences"]]
    recorded_extra = report["reimport"]["extra"][0]
    return dict(label_path=path, imported=observed, recorded_missing=report["reimport"]["missing"],
                recorded_extra_properties=recorded_extra,
                occurrence_match=with_residuals(expected["properties"], properties) if expected else None,
                expected_occurrence_paths=expected["occurrence_paths"] if expected else None,
                source_matcher_trace=expected["matcher"] if expected else None,
                recorded_unmatched_import_matches=[i for i, p in enumerate(properties)
                                                   if strict_edge(p, recorded_extra)],
                junction_expected_row=expected["matcher"]["verified_reconstructed_row"] if expected else None)


def exchanged_operands(loaded, source_operands, first, second, packet_properties):
    from experiments import mechanical_r2_system_cad as cad

    operands = []
    evidence = []
    for index, recorded in enumerate((first, second)):
        name, historical_index = recorded
        labels = {name, name.replace("/", "_")}
        owners = [(path, shape) for path, shape in label_tree(loaded) if path[-1] in labels]
        instance_properties = packet_properties.get(name)
        source_properties = (attempt(lambda: cad.properties(source_operands[index]))
                             if source_operands is not None else None)
        reference_basis = None
        if good_properties(source_properties):
            reference = source_properties
            reference_basis = "reconstructed source child"
        elif historical_index == 0 and len(owners) == 1:
            reference = instance_properties
            reference_basis = "recorded native instance properties for named singleton"
        else:
            reference = None
        inventory = []
        candidates = []
        for label_path, owner in owners:
            try:
                occurrences = list(solid_occurrences(owner))
            except Exception as exc:
                inventory.append(dict(label_path=label_path, error=error(exc)))
                continue
            for path, solid in occurrences:
                properties = attempt(lambda: cad.properties(solid))
                edge = strict_edge(reference, properties)
                inventory.append(dict(label_path=label_path, occurrence=path, properties=properties,
                                      strict_counterpart=edge,
                                      residual=residual(reference, properties)
                                      if good_properties(reference) and good_properties(properties) else None))
                if edge:
                    candidates.append((path, solid))
        singleton_reference = reference_basis != "reconstructed source child"
        candidate = (candidates[0] if len(owners) == len(candidates) == 1
                     and (not singleton_reference or len(inventory) == 1)
                     and all(good_properties(row.get("properties")) for row in inventory) else None)
        evidence.append(dict(recorded=recorded, label_paths=[path for path, _ in owners],
                             packet_instance_properties=instance_properties,
                             reconstructed_child_properties=source_properties,
                             reference_basis=reference_basis, named_occurrences=inventory,
                             selected_occurrence=candidate[0] if candidate else None,
                             status="resolved" if candidate else "unresolved historical index"))
        operands.append(candidate[1] if candidate else None)
    return operands, evidence


def replay_pair(loaded, operands, first, second, packet_properties, step_order, parent_window):
    if loaded is None:
        raise ValueError("Recorded assembly STEP import unavailable")
    selected, basis = exchanged_operands(loaded, operands, first, second, packet_properties)
    result = dict(representation="recorded assembly STEP import", operand_basis=basis,
                  variants=None, source_first_only_in_exchange=None,
                  source_second_only_in_exchange=None)
    if all(solid is not None for solid in selected):
        result["variants"] = attempt(lambda: variants(selected, step_order, parent_window))
        if operands is not None:
            swaps = ((operands[0], selected[1]), (selected[0], operands[1]))
            names = ("source_first_only_in_exchange", "source_second_only_in_exchange")
            for name, swap, operand_basis in zip(names, swaps, basis, strict=True):
                if good_properties(operand_basis["reconstructed_child_properties"]):
                    result[name] = attempt(lambda: observe_common(*(swap[index] for index in step_order)))
    return result


def run(inputs, out):
    out.mkdir(exist_ok=False)
    executing = dict(python=platform.python_version(), platform=platform.platform(),
                     thread_env={name: os.environ.get(name) for name in
                                 ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")})
    manifest = dict(producer=PRODUCER, packet=PACKET, hashes=inputs.hashes,
                    probe_sha256=digest(Path(__file__).read_bytes()),
                    executing=executing, pair_threshold_mm3=PAIR_TOL,
                    separate_guide_and_jacket_witness_threshold_mm3=WITNESS_TOL)
    try:
        executing["git"] = inputs.command("--version").decode().strip()
        design, report, runtime, packet_properties = inputs.verify()
        executing.update({name: metadata.version(name) for name in runtime["tools"]
                          if name != "python"})
        if any(executing.get(name) != version for name, version in runtime["tools"].items()):
            raise RuntimeError(f"Executing CAD runtime differs from recorded pins: {executing}")
        save(out, "inputs.json", manifest)
        import build123d as b

        save(out, "controls.json", dict(representation="analytic box controls", controls=controls()))
        expected_panel = attempt(lambda: panel_source(
            design, out, report, packet_properties["exterior/panel"]))
        if "error" in expected_panel:
            save(out, "panel-source-error.json", expected_panel)
            expected_panel = None

        cache = {}

        loaded_assembly = None
        for step_path in ("units/roof.step.gz", "assembly.step.gz"):
            evidence = {}
            try:
                with inputs.step(step_path, out) as (target, evidence):
                    loaded = b.import_step(target)
                if step_path == "assembly.step.gz":
                    loaded_assembly = loaded
                evidence["enumerated_solids"] = len(loaded.solids())
                evidence["label_paths"] = [path for path, _ in label_tree(loaded)]
                evidence["panel"] = attempt(lambda: exchange_panel(loaded, expected_panel, report))
            except Exception as exc:
                evidence["error"] = error(exc)
            save(out, step_path.replace("/", "-").removesuffix(".step.gz") + "-replay.json",
                 dict(representation=step_path, **evidence))

        for name, first, second in PAIRS:
            native = recorded_pair(report["pairs"], first, second)
            exchanged = recorded_pair(report["reimport"]["pair_report"], first, second)
            order_index = {first: 0, second: 1}
            source_order = [order_index[tuple(key)] for key in native["pair"]]
            step_order = [order_index[tuple(key)] for key in exchanged["pair"]]
            parent_window = not first[0].startswith("harness/")
            data = dict(recorded_native=native, recorded_step=exchanged,
                        source_argument_order=source_order, step_argument_order=step_order)
            try:
                operands, basis = source_solid(design, first, second, cache)
                data["source"] = dict(representation="bounded source reconstruction",
                                      operand_basis=basis)
            except Exception as exc:
                data["source"] = {"error": error(exc)}
                operands = None
            if operands is not None:
                data["source"]["variants"] = attempt(lambda: variants(operands, source_order, parent_window))

            data["exchange"] = attempt(lambda: replay_pair(
                loaded_assembly, operands, first, second, packet_properties, step_order, parent_window))
            save(out, name + ".json", data)
        return 0
    except Exception as exc:
        manifest["error"] = error(exc)
        return 1
    finally:
        save(out, "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", default="git", help="Git executable with both pinned objects available")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path, help="Fresh caller-owned directory with an existing parent")
    action.add_argument("--verify-inputs-only", action="store_true", help="Verify source and packet without CAD")
    options = parser.parse_args()
    inputs = Inputs(options.git)
    if options.verify_inputs_only:
        inputs.verify()
        for path in ("assembly.step.gz", "units/roof.step.gz"):
            inputs.packet(path)
        print(json.dumps({**SCOPE, "hashes": inputs.hashes}, indent=2))
        return 0
    return run(inputs, options.output)


if __name__ == "__main__":
    raise SystemExit(main())
