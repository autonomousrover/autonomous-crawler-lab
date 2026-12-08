#!/usr/bin/env python3
"""Guard research CI hydration, validation and site generation on the executing host."""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

VENDOR = Path("tools/dispatch-mechanical-r2/vendor")
POLICY = Path("configs/dispatch/research-history-policy.json")
DISPATCH = VENDOR / "scripts/job_dispatch.py"
BASE_POLICY = VENDOR / "references/dispatch-policy.json"
EXPECTED_VENDOR = {
    DISPATCH: "517c65631de83c6cda2888d627b73a36398658af0cdf1cd1ef61271d9ef1f604",
    BASE_POLICY: "0e6312ae6049c494d58259f9f1ae59d29ccbc5a18b636dd122aa3581ee4c3398",
}
DOCS_URL = "https://github.com/pwdel/autonomous-crawler-docs"
DOCS_REF = "refs/heads/main"
DOCS_PATH = Path(".reference/autonomous-crawler-docs")
HISTORICAL_BRANCHES = "+refs/heads/*:refs/remotes/origin/*"
GIT = ("git", "-c", "gc.auto=0", "-c", "maintenance.auto=false")


def write_json(path, payload):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def sha256(path):
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def run(cwd, *command, env=None):
    print("+", *command, flush=True)
    subprocess.run(command, cwd=cwd, check=True, env=env)


def git_output(cwd, *args):
    return subprocess.check_output([*GIT, *args], cwd=cwd, text=True).strip()


def require_sha(value):
    if not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("Expected a full Git commit SHA")
    return value


def verify_head(cwd, expected, label):
    if git_output(cwd, "rev-parse", "HEAD") != expected:
        raise ValueError(f"{label} HEAD differs from pinned commit {expected}")


def hydrate(root, evidence, lab_sha):
    verify_head(root, lab_sha, "Lab")
    shallow = git_output(root, "rev-parse", "--is-shallow-repository") == "true"
    unshallow = ["--unshallow"] if shallow else []
    run(root, *GIT, "fetch", "--tags", *unshallow, "origin", lab_sha, HISTORICAL_BRANCHES)
    run(root, *GIT, "sparse-checkout", "disable")
    if git_output(root, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Lab history is still shallow")
    verify_head(root, lab_sha, "Lab")

    remote = git_output(root, "ls-remote", "--exit-code", DOCS_URL, DOCS_REF)
    docs_sha, separator, ref = remote.partition("\t")
    if not separator or ref != DOCS_REF:
        raise ValueError(f"Expected exactly one Docs ref for {DOCS_REF}")
    require_sha(docs_sha)
    write_json(evidence / "sources-request.json", {
        "lab_sha": lab_sha, "docs_sha": docs_sha, "docs_ref": DOCS_REF, "docs_url": DOCS_URL,
    })
    docs = root / DOCS_PATH
    docs.mkdir(parents=True, exist_ok=False)
    run(docs, *GIT, "init")
    run(docs, *GIT, "remote", "add", "origin", DOCS_URL)
    run(docs, *GIT, "fetch", "--tags", "origin", docs_sha, HISTORICAL_BRANCHES)
    run(docs, *GIT, "checkout", "--detach", docs_sha)
    if git_output(docs, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Docs history is still shallow")
    verify_head(docs, docs_sha, "Docs")
    write_json(evidence / "sources.json", {
        "lab_sha": lab_sha, "docs_sha": docs_sha, "docs_ref": DOCS_REF, "docs_url": DOCS_URL,
    })


def validate(root, evidence, lab_sha):
    sources = json.loads((evidence / "sources.json").read_text())
    if sources["lab_sha"] != lab_sha:
        raise ValueError("Recorded Lab SHA differs from requested commit")
    docs = (root / DOCS_PATH).resolve()
    verify_head(root, lab_sha, "Lab")
    verify_head(docs, require_sha(sources["docs_sha"]), "Docs")
    environment = dict(os.environ, CRAWLER_DOCS_REPO=str(docs))
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_dispatch_research_history.py", "-v", env=environment)
    correction_tests = """import unittest
suite = unittest.TestSuite()
for pattern in ('test_mechanical_r2_material_plan.py', 'test_mechanical_r2_system_docking.py', 'test_mechanical_r2_gnss_finish_probe.py', 'test_mechanical_r2_pcb8_relief_probe.py', 'test_mechanical_r2_pcb8_topology_069.py', 'test_mechanical_r2_pcb8_local_trim_070.py', 'test_mechanical_r2_pv_fork_071.py', 'test_mechanical_r2_pv_fork_native_071.py', 'test_mechanical_r2_pv_fork_ci_071.py', 'test_mechanical_r2_pv_fork_evidence_071.py', 'test_mechanical_r2_pv_fork_observer_071.py', 'test_mechanical_r2_pv_fork_metadata_ci_071.py'):
    suite.addTests(unittest.defaultTestLoader.discover('tests', pattern=pattern))
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
"""
    run(root, sys.executable, "-c", correction_tests, env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_source_positive_probe.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_interface_corpus.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_pair_local_probe.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_source_probe.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_owned_controls.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_operand_state_probe.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_probe_controls.py", "-v", env=environment)
    run(root, "node", "--test", "tests/test_mechanical_r2_replay_capture.cjs", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_dispatch.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_mechanical_r2_interface_probe.py", "-v", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_research*.py", "-v", env=environment)
    run(root, "node", "--version", env=environment)
    run(root, "node", "--test", "tests/test_mechanical_r2_viewer.cjs", env=environment)
    run(root, "node", "--test", "tests/test_pi_policy_guide.cjs", env=environment)
    run(root, sys.executable, "-m", "unittest", "discover", "-s", "tests",
        "-p", "test_controller_protocol.py", "-v", env=environment)
    run(root, sys.executable, "scripts/check_research.py", "--source-repo", f"{DOCS_URL}={docs}",
        env=environment)
    run(root, sys.executable, "tools/research-workflow/scripts/research.py", "--root", ".", "visual-audit",
        env=environment)
    run(root, sys.executable, "tools/research-workflow/scripts/research.py", "--root", ".", "build",
        env=environment)
    site = root / "research-site"
    hashes = {str(path.relative_to(site)): sha256(path)
              for path in sorted(site.rglob("*")) if path.is_file()}
    if not hashes:
        raise ValueError("Research build generated no site files")
    write_json(evidence / "site-sha256.json", hashes)


def invoke(dispatch, argv, path):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = dispatch(argv)
    try:
        result = json.loads(output.getvalue())
    except json.JSONDecodeError:
        result = {"status": "error", "launcher_output": output.getvalue()}
    result["launcher_exit"] = code
    write_json(path, result)
    return result


def guard(dispatch, root, evidence, phase, job_id, lab_sha):
    options = ["--workspace", str(root), "--policy", str(root / POLICY)]
    admission = invoke(dispatch, ["check", *options], evidence / f"{phase}-admission.json")
    if admission["launcher_exit"] or admission["status"] != "ready":
        raise RuntimeError(f"Admission failed for {phase}")
    command = [sys.executable, "-B", str(Path(__file__).resolve()), phase, str(evidence), lab_sha]
    terminal_path = evidence / f"{phase}-terminal.json"
    terminal = invoke(dispatch, ["run", *options, "--job-id", job_id, "--", *command], terminal_path)
    if terminal.get("checkpoint"):
        checkpoint = Path(terminal["checkpoint"])
        if checkpoint.is_file():
            shutil.copyfile(checkpoint, evidence / f"{phase}-checkpoint.json")
            terminal["checkpoint_sha256"] = sha256(checkpoint)
        log = checkpoint.with_name("output.log")
        if log.is_file():
            shutil.copyfile(log, evidence / f"{phase}-output.log")
            terminal["log_sha256"] = sha256(log)
        write_json(terminal_path, terminal)
    if (terminal["launcher_exit"] or terminal["status"] != "succeeded"
            or terminal.get("exit_code") != 0 or "checkpoint_sha256" not in terminal
            or "log_sha256" not in terminal):
        raise RuntimeError(f"Phase {phase} failed; inspect {terminal_path}")


def main():
    root = Path(__file__).resolve().parents[1]
    if len(sys.argv) == 4:
        phase, directory, lab_sha = sys.argv[1:]
        {"hydrate": hydrate, "validate": validate}[phase](root, Path(directory), require_sha(lab_sha))
        return

    evidence = Path(os.environ["RESEARCH_CI_EVIDENCE"])
    lab_sha = require_sha(os.environ["GITHUB_SHA"])
    run_id, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    evidence.mkdir(parents=True, exist_ok=True)
    summary = {
        "status": "checking", "lab_sha": lab_sha, "github_run_id": run_id, "attempt": attempt,
        "python_version": sys.version, "python_executable": sys.executable,
        "runner_os": os.environ.get("RUNNER_OS"), "runner_arch": os.environ.get("RUNNER_ARCH"),
    }
    summary_path = evidence / "summary.json"
    write_json(summary_path, summary)
    try:
        if sys.version_info < (3, 11):
            raise RuntimeError("The runner must provide Python 3.11 or newer")
        hashes = {str(path): sha256(root / path) for path in (*EXPECTED_VENDOR, POLICY)}
        for path, expected in EXPECTED_VENDOR.items():
            if hashes[str(path)] != expected:
                raise ValueError(f"Vendored dispatch hash mismatch for {path}")
        summary["dispatch_sha256"] = hashes
        sys.path.insert(0, str(root / DISPATCH.parent))
        from job_dispatch import main as dispatch
        for phase in ("hydrate", "validate"):
            job_id = f"research-{run_id}-{attempt}-{phase}"
            summary.update(phase=phase, job_id=job_id)
            write_json(summary_path, summary)
            guard(dispatch, root, evidence, phase, job_id, lab_sha)
        summary.update(status="succeeded")
    except Exception as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        summary["evidence_sha256"] = {
            path.name: sha256(path)
            for path in sorted(evidence.iterdir()) if path.is_file() and path != summary_path
        }
        write_json(summary_path, summary)


if __name__ == "__main__":
    main()
