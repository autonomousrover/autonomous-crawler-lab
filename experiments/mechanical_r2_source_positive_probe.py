"""Check positive preservation for the single frozen PCB8 source pair."""
import argparse
import os
from pathlib import Path

from experiments import mechanical_r2_interface_corpus as core


MODULE_PATH = "experiments/mechanical_r2_source_positive_probe.py"


def run(out):
    out.mkdir(exist_ok=False)
    controls = core.controls
    source = core.source
    probe = source.probe
    manifest = {
        "schema_version": 1,
        "scope": "Standalone frozen PCB8 tray and contact-post screw",
        "qualification": "standalone-source-context",
        "stage064_analytic_gate": "failed-not-replaced",
        "status": "failed",
        "eligible_final_verdict": False,
        "started_at": controls.timestamp(),
        "source_commit": os.environ.get("GITHUB_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "producer": probe.PRODUCER,
        "packet": probe.PACKET,
        "executing": {"packages": {}},
        "inputs": {},
        "outputs": {},
        "unit_order": [],
        "pair_threshold_mm3": probe.PAIR_TOL,
        "witness_threshold_mm3": probe.WITNESS_TOL,
        "pcb8_expected_gross_mm3": core.PCB8_GROSS_MM3,
        "pcb8_preservation_limit_mm3": core.PCB8_PRESERVATION_MM3,
    }
    try:
        design, history = source.verify_inputs(manifest)
        for path in (core.pair_local.MODULE_PATH, core.MODULE_PATH, MODULE_PATH):
            manifest["inputs"][path] = probe.digest((probe.ROOT / path).read_bytes())

        name = "pcb8-positive"
        manifest["unit_order"].append(name)
        core.run_case(out, manifest, name, design, history, keys=core.PCB8)
        manifest["status"] = "diagnostic-completed"
        return 0
    except Exception as exc:
        manifest["error"] = probe.error(exc)
        return 1
    finally:
        manifest["finished_at"] = controls.timestamp()
        controls.write_json(out / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="Fresh caller-owned directory with an existing parent")
    return run(parser.parse_args().output)


if __name__ == "__main__":
    raise SystemExit(main())
