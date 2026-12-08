"""Measure only the frozen GNSS strip using the reviewed successor sources."""
import argparse
import json
import math
import os
from pathlib import Path
import platform
import re
import sys

from experiments import mechanical_r2_interface_probe as historical
from experiments import mechanical_r2_probe_controls as controls


MODE = "native-gnss067-attempt01"
PINSET = f"configs/dispatch/{MODE}-inputs.json"
STRIP = "wing/GNSS-socket-strip"
MATERIALS = "research/sources/mechanical-r2-materials-2026-12-05/materials.json"
INHERITED_PATHS = {
    "experiments/mechanical_r2_boolean.py",
    "experiments/mechanical_r2_cad.py",
    "experiments/mechanical_r2_checkpoints.py",
    "experiments/mechanical_r2_docking.py",
    "experiments/mechanical_r2_exterior.py",
    "experiments/mechanical_r2_features.py",
    "experiments/mechanical_r2_geometry.py",
    "experiments/mechanical_r2_inventory.py",
    "experiments/mechanical_r2_ligaments.py",
    "experiments/mechanical_r2_loads.py",
    "experiments/mechanical_r2_material_plan.py",
    "experiments/mechanical_r2_population.py",
    "experiments/mechanical_r2_routing.py",
    "experiments/mechanical_r2_routing_support.py",
    "experiments/mechanical_r2_study.py",
    "experiments/mechanical_r2_subassembly_run.py",
    "experiments/mechanical_r2_system_cad.py",
    "experiments/mechanical_r2_system_run.py",
    "experiments/mechanics.py",
    "experiments/packaging_cad.py",
    "experiments/solar_packaging.py",
    "experiments/solar_revision.py",
    historical.PANEL_SOURCE,
}
SUPPLEMENTAL_PATHS = {*controls.SOURCE_PATHS, MATERIALS,
                      "experiments/mechanical_r2_gnss_finish_probe.py"}
REPLACEMENTS = {
    "experiments/mechanical_r2_material_plan.py": (
        "7d21b289c5eeaa061d98b56016b296423ecb14b91f531a39df1c5c473a6f32d0",
        "f1ddf6091c9c19138405b55a44715271b1c17a869cba1839d506d2cad01b3e3f",
    ),
    "experiments/mechanical_r2_docking.py": (
        "983c9a32e2932878c2d09d8144019ea539aed08dc99e86ab94e8d5da8d062352",
        "21f34b772f6856ce6ff0702e3ef495ef18b2655667562578e2146d9f614a0987",
    ),
}
EXTENT_TOL_MM = .002


def verify_source_maps(frozen_hashes, executing_hashes, *, expected_frozen, supplemental_current):
    if len(frozen_hashes) != 30 or frozen_hashes != expected_frozen:
        raise ValueError("Archived 056 source map differs from the registered pins")
    prefix = f"{historical.PRODUCER}:"
    inherited = {
        key[len(prefix):]: digest for key, digest in frozen_hashes.items()
        if key.startswith(prefix + "experiments/") or key == prefix + historical.PANEL_SOURCE
    }
    if set(inherited) != INHERITED_PATHS or set(supplemental_current) != SUPPLEMENTAL_PATHS:
        raise ValueError("Unexpected GNSS executing source closure")
    if inherited.keys() & supplemental_current.keys():
        raise ValueError("Supplemental GNSS pins cannot override historical paths")
    for path, (old, new) in REPLACEMENTS.items():
        if inherited.get(path) != old:
            raise ValueError(f"Unexpected archived source digest: {path}")
        inherited[path] = new
    expected_current = {**inherited, **supplemental_current}
    if len(executing_hashes) != 28 or executing_hashes != expected_current:
        raise ValueError("GNSS executing source map differs from the registered successor pins")


def archive(inputs):
    """Validate the original packet independently of successor checkout bytes."""
    for rev in (historical.PRODUCER, historical.PACKET):
        if inputs.command("rev-parse", f"{rev}^{{commit}}").decode().strip() != rev:
            raise ValueError(f"Incorrect Git commit {rev}")
    runtime = json.loads(inputs.packet("runtime.json"))
    if (runtime["source_commit"], runtime["run_id"], runtime["stage_id"]) != (
            historical.PRODUCER, "056-run-01", "mechanical-checkpointed-system-056"):
        raise ValueError("Recorded producer identity mismatch")
    design = json.loads(inputs.blob(historical.PRODUCER, historical.FREEZE, historical.FREEZE_HASH))
    historical.require_digest(historical.canonical(design),
                              runtime["frozen_descriptor_canonical_sha256"], "canonical frozen descriptor")
    if historical.canonical(design) != historical.canonical(json.loads(inputs.packet("design.json"))):
        raise ValueError("Packet design differs from frozen producer descriptor")
    sources = {item["path"]: item["sha256"] for item in runtime["inputs"]}
    if len(sources) != len(runtime["inputs"]):
        raise ValueError("Duplicate runtime input paths")
    panel = design["exterior"]["panel_spec"]
    if (dict(path=historical.PANEL_SOURCE, sha256=historical.PANEL_HASH)
            != {key: panel[key] for key in ("path", "sha256")}
            or sources[historical.PANEL_SOURCE] != historical.PANEL_HASH):
        raise ValueError("Panel supplier geometry identity mismatch")
    geometry = {path for path in sources if path.startswith("experiments/")} | {historical.PANEL_SOURCE}
    if geometry != INHERITED_PATHS:
        raise ValueError("Unexpected frozen producer geometry closure")
    for path in sorted(geometry):
        inputs.blob(historical.PRODUCER, path, sources[path])
    report = json.loads(inputs.packet("cases/nominal-selected.json"))
    if report["reimport"]["missing"] != [["exterior/panel", 26]] or len(report["reimport"]["extra"]) != 1:
        raise ValueError("Recorded panel counterpart population differs")
    properties = json.loads(inputs.packet("native-properties.json"))["instances"]
    labels = {"exterior/panel", *(label for _, first, second in historical.PAIRS
                                   for label, _ in (first, second))}
    if any(not historical.good_properties(properties.get(label)) for label in labels):
        raise ValueError("Recorded native instance properties missing or invalid")
    statuses = ((True, True), (True, True), (True, False), (False, False))
    for (_, first, second), expected in zip(historical.PAIRS, statuses, strict=True):
        native = historical.recorded_pair(report["pairs"], first, second)
        imported = historical.recorded_pair(report["reimport"]["pair_report"], first, second)
        if ("error" in native, "error" in imported) != expected:
            raise ValueError(f"Unexpected recorded interface status: {first}, {second}")
        historical.seat_for(design, first, second)
    for path in ("assembly.step.gz", "units/roof.step.gz"):
        inputs.packet(path)
    return design, runtime["tools"], geometry


def checkout_file(path):
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Invalid executing input path: {path}")
    root = historical.ROOT
    candidate = root / relative
    if candidate.resolve(strict=True) != candidate or not candidate.is_file():
        raise ValueError(f"Expected a regular nonsymlink source file: {path}")
    return candidate


def read_pinset(inputs, manifest):
    head = manifest.get("head_commit")
    parent = manifest.get("source_commit")
    digest = manifest.get("pinset_sha256")
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}", head)
            or not isinstance(parent, str) or not re.fullmatch(r"[0-9a-f]{40}", parent)
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise ValueError("Missing hosted GNSS pinset and source binding")
    actual = inputs.command("rev-list", "--parents", "-n", "1", "HEAD").decode().split()
    if actual != [head, parent]:
        raise ValueError("GNSS checkout does not match the registered marker and parent")
    data = checkout_file(PINSET).read_bytes()
    historical.require_digest(data, digest, PINSET)
    if data != inputs.command("cat-file", "blob", f"{parent}:{PINSET}"):
        raise ValueError("GNSS pinset differs from the registered source tree")
    pins = json.loads(data)
    if (set(pins) != {"schema_version", "mode", "frozen_hashes", "supplemental_current"}
            or type(pins["schema_version"]) is not int or pins["schema_version"] != 1
            or pins["mode"] != MODE or set(pins["supplemental_current"]) != SUPPLEMENTAL_PATHS):
        raise ValueError("Unexpected GNSS pinset schema")
    return pins


def check_imports(verified_paths):
    import experiments

    root = historical.ROOT / "experiments"
    if {Path(path) for path in experiments.__path__} != {root}:
        raise ValueError("GNSS executing experiment namespace differs from the verified checkout")
    for name, module in tuple(sys.modules.items()):
        if name.startswith("experiments."):
            path = f"{name.replace('.', '/')}.py"
            if path not in verified_paths or getattr(module, "__file__", None) != str(checkout_file(path)):
                raise ValueError(f"Unverified executing experiment module: {name}")


def verify_inputs(manifest):
    inputs = historical.Inputs("git")
    inputs.env.update(GIT_NO_REPLACE_OBJECTS="1")
    pins = read_pinset(inputs, manifest)
    manifest["frozen_input_hashes"] = inputs.hashes
    design, tools, geometry = archive(inputs)
    manifest["archived_runtime_tools"] = tools
    digests = manifest["executing_source_hashes"] = {}
    material_bytes = None
    for path in sorted(geometry | SUPPLEMENTAL_PATHS):
        data = checkout_file(path).read_bytes()
        digests[path] = historical.digest(data)
        if path == MATERIALS:
            material_bytes = data
    verify_source_maps(inputs.hashes, digests, expected_frozen=pins["frozen_hashes"],
                       supplemental_current=pins["supplemental_current"])
    check_imports(digests)
    return design, json.loads(material_bytes)


def verify_runtime(manifest):
    observed = manifest["executing"] = {
        "python": platform.python_version(), "platform": platform.platform(),
        "executable": sys.executable, "packages": {},
        "thread_env": {name: os.environ.get(name) for name in controls.THREAD_VARS},
    }
    lock = checkout_file(controls.LOCK_PATH).read_bytes()
    historical.require_digest(lock, manifest["executing_source_hashes"][controls.LOCK_PATH],
                              controls.LOCK_PATH)
    controls.verify_runtime(observed, lock)
    packages = {**observed["packages"], "python": observed["python"]}
    if (len(observed["packages"]) != 58 or set(observed["thread_env"].values()) != {"1"}
            or any(packages.get(name) != version
                   for name, version in manifest["archived_runtime_tools"].items())):
        raise ValueError("GNSS runtime differs from the frozen CAD and one-thread pins")


def native_measure(descriptor):
    from build123d.persistence import serialize_shape
    from OCP.TopAbs import TopAbs_SOLID
    from experiments import mechanical_r2_cad as cad, mechanical_r2_system_cad as system_cad

    # run verified the file digests. Confirm the lazily imported modules use that closure.
    check_imports(INHERITED_PATHS | SUPPLEMENTAL_PATHS)
    shape = cad.native(descriptor)
    brep = serialize_shape(shape.wrapped)
    measured = {"valid": False}
    try:
        measured["solid_count"] = len(shape.solids())
        native = measured["properties"] = system_cad.properties(shape)
        lower, upper = native["bounds_mm"]
        measured["extent_mm"] = [hi - lo for lo, hi in zip(lower, upper, strict=True)]
        measured["valid"] = native["valid"] and shape.wrapped.ShapeType() == TopAbs_SOLID
    except Exception as exc:
        measured["property_error"] = historical.error(exc)
    return measured, brep


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def vector(value):
    return isinstance(value, (list, tuple)) and len(value) == 3 and all(map(finite_number, value))


def matrix(value, rows):
    return isinstance(value, (list, tuple)) and len(value) == rows and all(map(vector, value))


def valid_extent(measured, expected):
    extent = measured.get("extent_mm")
    prop = measured.get("properties", {})
    count = measured.get("solid_count")
    volume = prop.get("volume_mm3")
    bounds = prop.get("bounds_mm")
    if (measured.get("valid") is not True or type(count) is not int or count != 1
            or prop.get("valid") is not True or not finite_number(volume) or volume <= 0
            or not vector(extent) or not vector(prop.get("com_mm"))
            or not matrix(prop.get("central_inertia_mm5"), 3) or not matrix(bounds, 2)):
        return False
    actual = [hi - lo for lo, hi in zip(*bounds, strict=True)]
    return (all(span > 0 and math.isclose(span, value, rel_tol=1e-12, abs_tol=1e-12)
                for span, value in zip(actual, extent, strict=True))
            and math.dist(extent, expected) <= EXTENT_TOL_MM)


def identity(pinset_sha256, source_commit):
    return {"pinset_sha256": pinset_sha256, "source_commit": source_commit,
            "head_commit": os.environ.get("GITHUB_SHA"), "run_id": os.environ.get("GITHUB_RUN_ID"),
            "mode": MODE, "eligible_final_verdict": False}


def run(out, *, pinset_sha256=None, source_commit=None):
    out.mkdir(exist_ok=False)
    manifest = {**identity(pinset_sha256, source_commit), "schema_version": 1,
                "status": "failed", "fabrication_ready": False, "outputs": {},
                "started_at": controls.timestamp()}
    try:
        design, released = verify_inputs(manifest)
        verify_runtime(manifest)
        from experiments import mechanical_r2_material_plan as materials

        plan = materials.finished_plan(released)
        part = plan["parts"][STRIP]
        descriptor = design["instances"][STRIP]
        if descriptor["id"] != STRIP:
            raise ValueError("Frozen GNSS descriptor identity differs from its instance key")
        measured, brep = native_measure(descriptor)
        passed = bool(brep) and valid_extent(measured, part["cut_mm"])
        with (out / "gnss-finish.brep").open("xb") as stream:
            stream.write(brep)
        manifest["outputs"]["gnss-finish.brep"] = historical.digest(brep)
        report = {"part": STRIP, "expected_extent_mm": part["cut_mm"],
                  "stock_blank_mm": part["sheet_cut_mm"], "blank_xy_mm": part["blank_xy_mm"],
                  "stock": part["stock"], "measured": measured, "extent_tolerance_mm": EXTENT_TOL_MM,
                  "extent_pass": passed, "native_bore_measurement": False,
                  "eligible_final_verdict": False, "fabrication_ready": False}
        path = out / "gnss-finish.json"
        controls.write_json(path, report)
        manifest["outputs"][path.name] = historical.digest(path.read_bytes())
        if not passed:
            raise ValueError("Native GNSS measurement failed the integrity or extent gate")
        manifest["status"] = "diagnostic-completed"
        return 0
    except Exception as exc:
        manifest["error"] = historical.error(exc)
        return 1
    finally:
        manifest["finished_at"] = controls.timestamp()
        controls.write_json(out / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--output", type=Path)
    commands.add_argument("--verify-inputs-only", action="store_true")
    parser.add_argument("--pinset-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if args.verify_inputs_only:
        manifest = identity(args.pinset_sha256, args.source_commit)
        try:
            verify_inputs(manifest)
        except Exception as exc:
            manifest.update(status="failed", error=historical.error(exc))
            print(json.dumps(historical.safe(manifest), allow_nan=False))
            return 1
        manifest["status"] = "inputs-verified"
        print(json.dumps(manifest, allow_nan=False))
        return 0
    return run(args.output, pinset_sha256=args.pinset_sha256, source_commit=args.source_commit)


if __name__ == "__main__":
    raise SystemExit(main())
