"""Run bounded OCP 8 surface, seam and analytic Common controls."""
import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import sys

from experiments import mechanical_r2_interface_probe as probe


LOCK_PATH = "configs/mechanical-r2/cad-requirements-lock.txt"
SOURCE_PATHS = (
    "experiments/mechanical_r2_interface_probe.py",
    "experiments/mechanical_r2_probe_controls.py",
    LOCK_PATH,
)
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
EXPECTED_VOLUMES = {
    "disjoint": 0,
    "touching": 0,
    "positive_below_pair_gate": 5e-7,
    "positive_above_pair_gate": 2e-6,
}
VOLUME_TOL_MM3 = 1e-9


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, report):
    with path.open("x") as file:
        json.dump(probe.safe(report), file, indent=2, allow_nan=False)
        file.write("\n")


def verify_runtime(executing, lock):
    if executing["python"] != "3.11.15":
        raise RuntimeError(f"Expected Python 3.11.15, observed {executing['python']}")
    for pin in lock.decode().splitlines():
        name, expected = pin.split("==")
        actual = metadata.version(name)
        executing["packages"][name] = actual
        if actual != expected:
            raise RuntimeError(f"{name} requires {expected}, observed {actual}")


def record_unit(out, manifest, name, inspect):
    unit = manifest["units"][name] = {"started_at": timestamp()}
    try:
        report = probe.attempt(inspect)
        path = out / name
        write_json(path, report)
        manifest["outputs"][name] = probe.digest(path.read_bytes())
        if "error" in report:
            raise ValueError(f"{name}: {report['error']}")
        return report
    finally:
        unit["finished_at"] = timestamp()


def valid_faces(report):
    if report["valid"] is not True:
        raise ValueError("Analytic shape failed BRep validity")
    return [row for row in report["subshapes"] if row["shape_type"] == "TopAbs_FACE"]


def check_box(report):
    faces = valid_faces(report)
    if len(faces) != 6 or any(face["surface"] not in ("GeomAbs_Plane", "GeomAbs_SurfaceType.GeomAbs_Plane")
                              or face["seam_occurrences"] != [] for face in faces):
        raise ValueError("Box must have six planar faces without seams")


def check_cylinder(report):
    periodic = [face for face in valid_faces(report) if face["surface"] in ("GeomAbs_Cylinder", "GeomAbs_SurfaceType.GeomAbs_Cylinder")]
    if len(periodic) != 1:
        raise ValueError("Cylinder must have one periodic cylindrical face")
    seams = periodic[0]["seam_occurrences"]
    if not isinstance(seams, list) or not seams:
        raise ValueError("Periodic cylinder face has no verified seam occurrence")


def check_controls(controls):
    if controls.keys() != EXPECTED_VOLUMES.keys():
        raise ValueError("Expected all four analytic Common controls")
    for name, expected in EXPECTED_VOLUMES.items():
        control = controls[name]
        if control.get("expected_mm3") != expected or control.get("agrees") is not True:
            raise ValueError(f"Analytic Common control disagrees: {name}")
        observed = control["observed"]
        volume = observed["gross_mm3"]
        unchanged = observed["operands_unchanged"]
        if (type(volume) not in (int, float) or not math.isfinite(volume) or volume < 0
                or not math.isclose(volume, expected, rel_tol=0, abs_tol=VOLUME_TOL_MM3)
                or observed["errors"] != [] or len(unchanged) != 2
                or any(flag is not True for flag in unchanged)
                or observed["exceeds_pair_threshold"] is not (expected > probe.PAIR_TOL)):
            raise ValueError(f"Invalid analytic Common observation: {name}")


def run(out):
    out.mkdir(exist_ok=False)
    executing = {"packages": {}}
    manifest = {
        "schema_version": 1,
        "scope": "Bounded native compatibility and analytic geometry controls",
        "status": "failed",
        "eligible_final_verdict": False,
        "started_at": timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "next_step": "Review retained controls before separately authorizing any recorded geometry work",
        "executing": executing,
        "inputs": {},
        "outputs": {},
        "units": {},
    }
    try:
        executing.update(
            python=platform.python_version(),
            platform=platform.platform(),
            executable=sys.executable,
            thread_env={name: os.environ.get(name) for name in THREAD_VARS},
        )
        lock = (probe.ROOT / LOCK_PATH).read_bytes()
        for path in SOURCE_PATHS:
            data = lock if path == LOCK_PATH else (probe.ROOT / path).read_bytes()
            manifest["inputs"][path] = probe.digest(data)
        verify_runtime(executing, lock)

        import build123d as b

        check_box(record_unit(out, manifest, "box.json", lambda: probe.inspect_shape(b.Box(1, 1, 1))))
        check_cylinder(record_unit(out, manifest, "cylinder.json",
                                   lambda: probe.inspect_shape(b.Cylinder(1, 1))))
        check_controls(record_unit(out, manifest, "controls.json", probe.controls))
        manifest["status"] = "controls-passed"
        return 0
    except Exception as exc:
        manifest["error"] = probe.error(exc)
        return 1
    finally:
        manifest["finished_at"] = timestamp()
        write_json(out / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh caller-owned directory with an existing parent")
    return run(parser.parse_args().output)


if __name__ == "__main__":
    raise SystemExit(main())
