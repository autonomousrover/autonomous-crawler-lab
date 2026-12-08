"""Specific, guarded PV071 native method CI; never C00-C09 target acceptance.

Source A is reviewed before a first-created PUSH B changes only the known
workflow. Expensive commands run through the unchanged shared-state070 guard.
This module's import and source/result validation use only the standard library.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import selectors
import shutil
import signal
import subprocess
import sys
import time
import traceback
import unittest

RUNNER = "tools/pv071_native_ci.py"
WORKFLOW = ".github/workflows/mechanical-r2.yml"
CLOSURE = "configs/mechanical-r2/pv071-native-ci-closure.json"
POLICY = "configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json"
LAUNCHER = "tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py"
INSTALLER = "tools/dispatch-mechanical-r2/install_native_python.py"
LOCK = "configs/mechanical-r2/cad-requirements-lock.txt"
NATIVE = "experiments/mechanical_r2_pv_fork_mount_native_071.py"
REPOSITORY = "pwdel/autonomous-crawler-lab"
THREADS = {name: "1" for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
FILE_MAX = 1048576
REPORT_MAX = 4194304
TERMINAL_MAX = 8192
FIXED = {'experiments/mechanical_r2_cad.py': '4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d',
 'experiments/mechanical_r2_boolean.py': 'ac6921e3e540862207f0e4df64b48b113e4db5aa8a57a12db8807be0fff0e62b',
 'configs/mechanical-r2/cad-requirements-lock.txt': '94ac369b53ce8f61b9443a06126d0c2315431527a06f8b9b3b42ae78051b2e4b',
 'experiments/mechanical_r2_pv_fork_mount_native_071.py': 'b14b4a8a5fa356e48818304e5142bf2b7eab4a9177e15c3a0e0d2d1f5646e466',
 'tests/test_mechanical_r2_pv_fork_native_071.py': 'b681d010c889d4337466f234ab893df9ada5c0d28cc12b6dedc07940daea1a94',
 'tools/dispatch-mechanical-r2/install_native_python.py': '7c79faac4191f11b6e5b46d1aa426ce3e8d692e6e496f7ad24a4d7f74afe1677',
 'tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py': '517c65631de83c6cda2888d627b73a36398658af0cdf1cd1ef61271d9ef1f604',
 'tools/dispatch-mechanical-r2/vendor/references/dispatch-policy.json': '0e6312ae6049c494d58259f9f1ae59d29ccbc5a18b636dd122aa3581ee4c3398',
 'configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json': '19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a'}
WORKFLOW_TEMPLATE = "name: Qualify PV071 native software\non:\n  push:\n    branches: ['ci/pv071-native-*']\npermissions:\n  contents: read\njobs:\n  native-method:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 30\n    steps:\n      - uses: actions/checkout@v7.0.1\n        with:\n          ref: ${{ github.sha }}\n          fetch-depth: 2\n          persist-credentials: false\n          sparse-checkout-cone-mode: false\n          sparse-checkout: |\n            .github/workflows/mechanical-r2.yml\n            tools/pv071_native_ci.py\n            tools/dispatch-mechanical-r2/install_native_python.py\n            tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py\n            tools/dispatch-mechanical-r2/vendor/references/dispatch-policy.json\n            configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json\n            configs/mechanical-r2/cad-requirements-lock.txt\n            configs/mechanical-r2/pv071-native-ci-closure.json\n            experiments/mechanical_r2_cad.py\n            experiments/mechanical_r2_boolean.py\n            experiments/mechanical_r2_pv_fork_mount_native_071.py\n            tests/test_mechanical_r2_pv_fork_native_071.py\n      - name: Run the guarded native method validation\n        run: python3 -B tools/pv071_native_ci.py orchestrate --out .tools/pv071-native-ci-evidence\n      - uses: actions/upload-artifact@v7.0.2\n        if: always()\n        with:\n          name: pv071-native-ci-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}\n          path: |\n            .tools/pv071-native-ci-evidence/summary/\n            .tools/pv071-native-ci-evidence/reports/\n            .tools/pv071-native-ci-evidence/logs/\n          include-hidden-files: true\n          if-no-files-found: error\n          retention-days: 14\n"
EXPECTED_IDS = ['test_mechanical_r2_pv_fork_native_071.NativeConstructionTests.test_axial_and_zero_travel_reduce_to_independent_positive_cylinders',
 'test_mechanical_r2_pv_fork_native_071.NativeConstructionTests.test_driver_fixed_plane_clip_matches_independent_reference_and_end_state',
 'test_mechanical_r2_pv_fork_native_071.NativeConstructionTests.test_driver_rejects_wrong_initial_plane_and_travel_beyond_ending',
 'test_mechanical_r2_pv_fork_native_071.NativeConstructionTests.test_independent_boundary_parts_have_expected_volume_and_disjoint_interiors',
 'test_mechanical_r2_pv_fork_native_071.NativeConstructionTests.test_rectangle_witness_end_cylinders_and_inclusive_caps_are_real_material',
 'test_mechanical_r2_pv_fork_native_071.NativeConstructionTests.test_signed_oblique_sweeps_cover_height_regimes_and_independent_material',
 'test_mechanical_r2_pv_fork_native_071.SegmentContractTests.test_known_closure_validates_fixed_sources_without_loading_native',
 'test_mechanical_r2_pv_fork_native_071.SegmentContractTests.test_missing_unknown_and_partial_closure_fail_before_native_loading',
 'test_mechanical_r2_pv_fork_native_071.SegmentContractTests.test_segment_preserves_exact_signed_inputs_and_zero_motion',
 'test_mechanical_r2_pv_fork_native_071.SegmentContractTests.test_segment_rejects_invalid_or_out_of_domain_motion']


class Denied(RuntimeError):
    pass


class ObservationIncomplete(RuntimeError):
    pass


def _bytes(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n"


def _write(path, value, *, replace=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = _bytes(value)
    if replace:
        temporary = path.with_name(path.name + ".tmp")
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    else:
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())


def _read(path, limit=REPORT_MAX):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
        raise ValueError("Missing, symlinked or oversized input: " + str(path))
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Input exceeded its byte limit")
    return raw


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("Nonfinite JSON constant: " + value)

    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
    _bytes(result)  # Also rejects an overflowed numeric exponent.
    return result


def _file(root, name):
    relative = Path(name)
    if relative.is_absolute() or any(part in (".", "..") for part in relative.parts):
        raise ValueError("Input must be repository-relative")
    path = Path(root)
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("Symlinked input is not authenticated")
    if not path.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError("Input escaped the checkout")
    return path


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _hex40(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def _load_fixed(root, name):
    path = _file(root, name)
    if _sha(_read(path, FILE_MAX)) != FIXED[name]:
        raise ValueError("Fixed source SHA changed: " + name)
    spec = importlib.util.spec_from_file_location("_pv071_ci_" + Path(name).stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _source(root, context):
    required = {"repository", "runner_environment", "event_name", "run_id", "run_attempt", "ref",
                "github_sha", "head", "parents", "message", "changes", "producer_tree",
                "execution_tree", "producer_files", "event"}
    if type(context) is not dict or set(context) != required:
        raise ValueError("Unknown or partial source context")
    match = re.fullmatch(r"refs/heads/ci/pv071-native-([0-9a-f]{40})", context["ref"])
    if (not match or context["repository"] != REPOSITORY or context["runner_environment"] != "github-hosted" or
            context["event_name"] != "push" or context["run_attempt"] != "1" or
            type(context["run_id"]) is not str or not re.fullmatch(r"[1-9][0-9]*", context["run_id"])):
        raise ValueError("Ineligible repository, host, event, branch or run attempt")
    producer, execution = match[1], context["head"]
    subject = "Qualify PV071 native software " + producer
    event = context["event"]
    if (not _hex40(execution) or execution == producer or context["github_sha"] != execution or
            context["parents"] != [producer] or context["message"] != subject or
            context["changes"] != ["M\t" + WORKFLOW] or type(event) is not dict or
            event.get("created") is not True or event.get("deleted") is not False or
            event.get("forced") is not False or event.get("before") != "0" * 40 or
            event.get("after") != execution or event.get("head_commit", {}).get("message") != subject or
            not _hex40(context["producer_tree"]) or not _hex40(context["execution_tree"]) or
            context["producer_tree"] == context["execution_tree"]):
        raise ValueError("Execution marker differs from the immutable one-file push profile")
    producer_files = context["producer_files"]
    if type(producer_files) is not dict or set(producer_files) != {*FIXED, RUNNER, CLOSURE}:
        raise ValueError("Producer input roster changed")
    inventory = {}
    for name in producer_files:
        raw = _read(_file(root, name), FILE_MAX)
        digest = _sha(raw)
        if digest != producer_files[name] or (name in FIXED and digest != FIXED[name]):
            raise ValueError("Current bytes differ from fixed/producer input: " + name)
        inventory[name] = {"sha256": digest, "bytes": len(raw)}
    if _read(_file(root, WORKFLOW), FILE_MAX) != WORKFLOW_TEMPLATE.encode():
        raise ValueError("Execution workflow differs from the reviewed branch-only template")
    helper = _load_fixed(root, NATIVE)  # Its import is authenticated and stdlib-only.
    helper.validate_closure(_file(root, CLOSURE))
    return {"producer": producer, "execution": execution, "producer_tree": context["producer_tree"],
            "execution_tree": context["execution_tree"], "inputs": inventory,
            "workflow_sha256": _sha(WORKFLOW_TEMPLATE.encode()), "source_verified": True}


def validate_results(report, *, producer, execution):
    required = {"schema_version", "status", "producer", "execution", "require_native", "tests_run",
                "selected_ids", "started_ids", "success_ids", "failures", "errors", "skipped",
                "expected_failures", "unexpected_successes", "was_successful", "elapsed_seconds",
                "child_timeout_seconds"}
    if type(report) is not dict or set(report) != required:
        raise ValueError("Unknown or partial native result report")
    if (type(report["schema_version"]) is not int or report["schema_version"] != 1 or
            report["status"] != "completed" or report["producer"] != producer or report["execution"] != execution or
            report["require_native"] is not True or type(report["tests_run"]) is not int or report["tests_run"] != 10 or
            report["was_successful"] is not True or type(report["child_timeout_seconds"]) is not int or
            report["child_timeout_seconds"] != 240):
        raise ValueError("Native result identity, mode or completed count changed")
    for name in ("selected_ids", "started_ids", "success_ids"):
        if report[name] != EXPECTED_IDS or type(report[name]) is not list:
            raise ValueError("Exact ten native methods must each run and pass once")
    for name in ("failures", "errors", "skipped", "expected_failures", "unexpected_successes"):
        if type(report[name]) is not list or report[name]:
            raise ValueError("Native controls include a failure, error or skip")
    elapsed = report["elapsed_seconds"]
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or not 0 <= elapsed <= 240:
        raise ValueError("Native elapsed time is invalid or beyond the child limit")


def _pins(root):
    raw = _read(_file(root, LOCK), FILE_MAX)
    if _sha(raw) != FIXED[LOCK]:
        raise ValueError("Native lock SHA changed")
    pins = dict(line.split("==", 1) for line in raw.decode().splitlines())
    if len(pins) != 58:
        raise ValueError("Native lock roster changed")
    return pins


def _runtime(root, output, record):
    required = {"schema_version", "python", "system", "machine", "lock_sha256", "pins", "threads",
                "runtime_identity", "toolchain_path", "toolchain_bytes", "scratch_accounting"}
    if type(record) is not dict or set(record) != required:
        raise ValueError("Partial or unknown runtime report")
    if (type(record["schema_version"]) is not int or record["schema_version"] != 1 or
            record["python"] != "3.11.15" or record["system"] != "Linux" or record["machine"] != "x86_64" or
            record["lock_sha256"] != FIXED[LOCK] or record["pins"] != _pins(root) or record["threads"] != THREADS):
        raise ValueError("Native runtime, package, lock or thread identity changed")
    tools = Path(output) / "toolchain"
    identity = record["runtime_identity"]
    if (type(identity) is not dict or identity.get("version") != "3.11.15" or
            not identity.get("pip") or Path(identity.get("prefix", "")).resolve() != (tools / "venv").resolve() or
            Path(record["toolchain_path"]).resolve() != tools.resolve() or
            type(record["toolchain_bytes"]) is not int or record["toolchain_bytes"] < 0):
        raise ValueError("Native venv identity or retained toolchain inventory changed")
    base, library = Path(identity.get("base_prefix", "")), Path(identity.get("mapped_libpython", ""))
    if not base.is_absolute() or not library.is_absolute() or not library.is_relative_to(base / "lib"):
        raise ValueError("Native libpython is outside its reported base prefix")
    if record["scratch_accounting"] != "dispatcher-owned TMPDIR only; retained toolchain reported separately":
        raise ValueError("Runtime report overstates scratch accounting")


def _environment(env, root):
    result = {key: value for key, value in env.items() if not key.startswith("PYTHON")}
    result.update(THREADS)
    result.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", GIT_NO_LAZY_FETCH="1",
                  GIT_NO_REPLACE_OBJECTS="1", PV071_REQUIRE_NATIVE="1",
                  PV071_NATIVE_SOURCE_CLOSURE=str(Path(root) / CLOSURE))
    return result


def _invoke(argv, *, cwd, env):
    # No separate observation timeout/retry competes with the720s job supervisor.
    return subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _state_root(env):
    return Path(env.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "autonomousrover-dispatch"


def _phase(root, output, env, phase, command, run_id, invoke, *, injected_adapter=False):
    cli = [sys.executable, "-B", str(Path(root) / LAUNCHER)]
    options = ["--workspace", str(root), "--policy", str(Path(root) / POLICY)]
    intent = {"phase": phase, "job_id": "pv071-native-ci-" + run_id + "-" + phase,
              "state_root": str(_state_root(env)), "child_command": list(map(str, command))}
    _write(Path(output) / "reports" / (phase + "-intent.json"), intent)
    for action in ("check", "run"):
        argv = [*cli, action, *options]
        if action == "run":
            argv += ["--job-id", intent["job_id"], "--", *map(str, command)]
        completed = invoke(argv, cwd=Path(root), env=env)
        for channel in ("stdout", "stderr"):
            raw = getattr(completed, channel) or b""
            if type(raw) is str:
                raw = raw.encode()
            (Path(output) / "logs" / (phase + "-" + action + "." + channel)).write_bytes(raw)
        response = _json(completed.stdout)
        _write(Path(output) / "reports" / (phase + "-" + action + ".json"), response)
        if action == "check":
            if completed.returncode or response.get("status") != "ready":
                raise Denied("Admission denied or unavailable for " + phase)
            continue
        checkpoint = response.get("checkpoint")
        if not checkpoint and not injected_adapter:
            raise ValueError("Guarded phase has no durable checkpoint")
        if checkpoint:
            checkpoint = Path(checkpoint)
            expected = _state_root(env) / "jobs" / intent["job_id"] / "checkpoint.json"
            # A test-injected checkpoint can be within its owned output tree;
            # production execution accepts only the dispatcher's exact job path.
            inside_output = checkpoint.resolve().is_relative_to(Path(output).resolve())
            if checkpoint.resolve() != expected.resolve() and not (injected_adapter and inside_output):
                raise ValueError("Unowned dispatcher checkpoint")
            if not injected_adapter:
                saved = _json(_read(checkpoint, FILE_MAX))
                if (saved != response or saved.get("workspace") != str(root) or
                        saved.get("policy") != _json(_read(Path(root) / POLICY, FILE_MAX)) or
                        saved.get("command") != list(map(str, command))):
                    raise ValueError("Durable dispatcher checkpoint differs from the actual phase")
            if checkpoint.is_file() and not checkpoint.is_symlink():
                shutil.copyfile(checkpoint, Path(output) / "reports" / (phase + "-checkpoint.json"))
            log = checkpoint.with_name("output.log")
            if log.is_file() and not log.is_symlink():
                shutil.copyfile(log, Path(output) / "logs" / (phase + "-dispatcher.log"))
        if (completed.returncode or response.get("status") != "succeeded" or
                response.get("exit_code") != 0 or response.get("job_id") != intent["job_id"]):
            raise RuntimeError("Guarded " + phase + " phase did not succeed")


def _ref(output, path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(Path(output).resolve()):
        raise ValueError("Unowned evidence reference")
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while chunk := stream.read(65536):
            count += len(chunk)
            digest.update(chunk)
    return {"path": path.relative_to(output).as_posix(), "bytes": count, "sha256": digest.hexdigest()}


def _finish(output, status, source, error=None):
    output = Path(output)
    if error is not None:
        _write(output / "reports/failure.json", error)
    files = []
    for directory in ("reports", "logs"):
        for path in sorted((output / directory).rglob("*")):
            if path.is_file():
                files.append(_ref(output, path))
    index = output / "reports/evidence-index.json"
    _write(index, {"schema_version": 1, "files": files})
    reports = {}
    for name in ("source", "runtime", "tests"):
        path = output / "reports" / (name + ".json")
        if path.is_file():
            reports[name] = _ref(output, path)
    manifest = {"schema_version": 1, "kind": "pv071-native-method-ci", "status": status,
                "producer": source.get("producer"), "execution": source.get("execution"),
                "producer_tree": source.get("producer_tree"), "execution_tree": source.get("execution_tree"),
                "source_verified": source.get("source_verified", False), "eligible_target_fit": False,
                "eligible_research_collector": False, "reports": reports, "evidence_index": _ref(output, index)}
    if len(_bytes(manifest)) > TERMINAL_MAX:
        raise ValueError("Compact CI terminal exceeded8KiB")
    _write(output / "summary/manifest.json", manifest)


def run(root, output, context, env, *, invoke=None):
    root, output = Path(root), Path(output)
    if not root.is_absolute() or not output.is_absolute() or not output.resolve().is_relative_to((root / ".tools").resolve()):
        raise ValueError("CI output must be a new owned directory below checkout/.tools")
    if output.exists() or output.is_symlink():
        raise ValueError("Existing CI evidence must never be overwritten or retried")
    for directory in ("summary", "reports", "logs"):
        (output / directory).mkdir(parents=True)
    source, status, error = {}, "rejected", None
    try:
        _write(output / "reports/source.json", {"context": context, "verified": False})
        source = _source(root, context)
        # This file is a new verified receipt; preserve the original context.
        _write(output / "reports/source-verification.json", source)
        child_env = _environment(env, root)
        injected_adapter = invoke is not None
        invoke = _invoke if invoke is None else invoke
        status = "failed"
        _phase(root, output, child_env, "install", [sys.executable, "-B", str(root / RUNNER),
               "install", "--out", str(output)], context["run_id"], invoke, injected_adapter=injected_adapter)
        runtime = _json(_read(output / "reports/runtime.json"))
        _runtime(root, output, runtime)
        # The retained ELF runtime must resolve its own libpython before this
        # second process can start. Its real identity is rechecked inside the
        # guarded tests phase; composing the reviewed path itself needs no child.
        library = str(Path(runtime["runtime_identity"]["base_prefix"]) / "lib")
        prior_library = child_env.get("LD_LIBRARY_PATH")
        test_env = {**child_env, "LD_LIBRARY_PATH": library + (":" + prior_library if prior_library else "")}
        _phase(root, output, test_env, "tests", [str(output / "toolchain/venv/bin/python"),
               "-s", "-B", str(root / RUNNER), "tests", "--out", str(output),
               "--child-timeout", "240"], context["run_id"], invoke, injected_adapter=injected_adapter)
        validate_results(_json(_read(output / "reports/tests.json")),
                         producer=source["producer"], execution=source["execution"])
        if not injected_adapter:
            supervised = _json(_read(output / "reports/native-child-terminal.json"))
            observed = supervised.get("completion_observed_elapsed_seconds")
            if (supervised.get("deadline_met") is not True or supervised.get("reaped") is not True or
                    supervised.get("output_eof") is not True or supervised.get("returncode") != 0 or
                    supervised.get("timed_out") is not False or supervised.get("cleanup_error") is not None or
                    type(observed) not in (int, float) or not math.isfinite(observed) or not 0 <= observed <= 240):
                raise ValueError("Independent native supervisor did not observe timely complete success")
        status = "passed"
    except Denied as exc:
        status, error = "denied", {"type": type(exc).__name__, "message": str(exc)}
    except subprocess.TimeoutExpired as exc:
        status = "observation-incomplete"
        error = {"type": type(exc).__name__, "message": str(exc), "liveness": "unknown; inspect the same handle"}
        for name, raw in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            if raw:
                (output / "logs" / ("observation-timeout." + name)).write_bytes(raw if isinstance(raw, bytes) else raw.encode())
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        _finish(output, status, source, error)
    return 0 if status == "passed" else 1


def _git(root, *args, raw=False):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    value = subprocess.check_output(["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false", *args], cwd=root, env=env)
    return value if raw else value.decode().strip()


def _context(root, env):
    head, *parents = _git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()
    if len(parents) != 1:
        raise ValueError("Execution must have exactly one producer parent")
    producer = parents[0]
    if _git(root, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Tracked source changes are not eligible")
    event_raw = _json(_read(Path(env["GITHUB_EVENT_PATH"]), FILE_MAX))
    event = {key: event_raw.get(key) for key in ("created", "deleted", "forced", "before", "after")}
    event["head_commit"] = {"message": event_raw.get("head_commit", {}).get("message")}
    return {"repository": env["GITHUB_REPOSITORY"], "runner_environment": env.get("RUNNER_ENVIRONMENT"),
            "event_name": env["GITHUB_EVENT_NAME"], "run_id": env["GITHUB_RUN_ID"],
            "run_attempt": env["GITHUB_RUN_ATTEMPT"], "ref": env["GITHUB_REF"],
            "github_sha": env["GITHUB_SHA"], "head": head, "parents": parents,
            "message": _git(root, "log", "-1", "--format=%s"),
            "changes": _git(root, "diff-tree", "--no-commit-id", "--name-status", "-r", head).splitlines(),
            "producer_tree": _git(root, "rev-parse", producer + "^{tree}"),
            "execution_tree": _git(root, "rev-parse", head + "^{tree}"),
            "producer_files": {name: _sha(_git(root, "show", producer + ":" + name, raw=True))
                               for name in (*FIXED, RUNNER, CLOSURE)}, "event": event}


def _require_guard(root, env, phase):
    job_id = "pv071-native-ci-" + env["GITHUB_RUN_ID"] + "-" + phase
    checkpoint = _state_root(env) / "jobs" / job_id / "checkpoint.json"
    deadline = time.monotonic() + 2
    while True:
        try:
            record = _json(_read(checkpoint, FILE_MAX))
            if record.get("status") == "running":
                break
        except (OSError, ValueError):
            pass
        if time.monotonic() >= deadline:
            raise ValueError("No live shared-state reservation checkpoint for " + phase)
        time.sleep(0.05)
    if (record.get("job_id") != job_id or Path(record.get("workspace", "")).resolve() != root.resolve() or
            record.get("policy") != _json(_read(root / POLICY, FILE_MAX)) or
            record.get("process_group") != os.getpgid(0) or
            Path(record.get("scratch_path", "")).resolve() != Path(env.get("TMPDIR", "")).resolve() or
            not Path(env["TMPDIR"]).resolve().is_relative_to(checkpoint.parent.resolve())):
        raise ValueError("Guarded child differs from its owned reservation/scratch/policy")


def _toolchain_bytes(path):
    return sum((Path(directory) / name).stat().st_size
               for directory, _, names in os.walk(path, followlinks=False)
               for name in names if not (Path(directory) / name).is_symlink())


def _command(argv, root, env):
    subprocess.run(list(map(str, argv)), cwd=root, env=env, check=True)


def _install(root, output, env):
    _require_guard(root, env, "install")
    context = _context(root, env)
    _source(root, context)
    installer = _load_fixed(root, INSTALLER)
    tools, reports = output / "toolchain", output / "reports"
    tools.mkdir()
    python, identity = installer.native_python(env, tools, reports)
    _write(reports / "native-python.json", {"executable": str(python), **identity})
    prefix = Path(identity["expected_prefix"])
    child_env = installer.loader_environment(prefix, env)
    venv = tools / "venv"
    _command([python, "-I", "-m", "venv", venv], root, child_env)
    executable = venv / "bin/python"
    installer.runtime_identity(executable, prefix, child_env, venv=venv)
    _command([executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
              "--only-binary=:all:", "--no-deps", "-r", root / LOCK], root, child_env)
    _command([executable, "-m", "pip", "check"], root, child_env)
    observed = installer.runtime_identity(executable, prefix, child_env, venv=venv)
    code = ("import importlib.metadata as m,json,platform,sys;from pathlib import Path;"
            "pins=dict(x.split('==',1) for x in Path(sys.argv[1]).read_text().splitlines());"
            "print(json.dumps(dict(python=platform.python_version(),system=platform.system(),"
            "machine=platform.machine(),pins={n:m.version(n) for n in pins})))")
    actual = _json(subprocess.check_output([str(executable), "-I", "-c", code, str(root / LOCK)], cwd=root, env=child_env))
    record = {"schema_version": 1, **actual, "lock_sha256": FIXED[LOCK], "threads": {key: child_env.get(key) for key in THREADS},
              "runtime_identity": observed, "toolchain_path": str(tools), "toolchain_bytes": _toolchain_bytes(tools),
              "scratch_accounting": "dispatcher-owned TMPDIR only; retained toolchain reported separately"}
    _runtime(root, output, record)
    _write(reports / "runtime.json", record)


def _recheck_runtime(root, output, env):
    record = _json(_read(output / "reports/runtime.json"))
    _runtime(root, output, record)
    installer = _load_fixed(root, INSTALLER)
    identity = record["runtime_identity"]
    child_env = installer.loader_environment(Path(identity["base_prefix"]), env)
    actual = installer.runtime_identity(sys.executable, Path(identity["base_prefix"]), child_env,
                                        venv=output / "toolchain/venv")
    if actual != identity or {name: metadata.version(name) for name in _pins(root)} != record["pins"]:
        raise ValueError("Actual native runtime identity changed before tests")
    return child_env


def _test_supervisor(root, output, env, limit):
    if limit != 240:
        raise ValueError("Native test child limit must remain240seconds")
    _require_guard(root, env, "tests")
    context = _context(root, env)
    source = _source(root, context)
    child_env = _environment(_recheck_runtime(root, output, env), root)
    log_path = output / "logs/native-tests.log"
    process = None
    selector = selectors.DefaultSelector()
    began = time.monotonic()  # Before spawn: includes the child's bootstrap/auth.
    deadline = began + limit
    completion_observed = None
    timed_out, termination_sent, kill_sent = False, False, False
    reaped, returncode, output_eof = False, None, False

    def observe_completion():
        nonlocal completion_observed
        code = process.poll()
        if code is not None and completion_observed is None:
            completion_observed = time.monotonic()
        return code

    try:
        process = subprocess.Popen([sys.executable, "-s", "-B", str(root / RUNNER), "_suite", "--out", str(output)],
                                   cwd=root, env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        selector.register(process.stdout, selectors.EVENT_READ)
        _write(output / "reports/native-child.json", {"pid": process.pid, "supervisor_pid": os.getpid(),
               "process_group": os.getpgid(0), "child_timeout_seconds": limit})
        with log_path.open("xb") as log:
            while True:
                code = observe_completion()
                now = time.monotonic()
                # An already-exited child is not credited if its completion was
                # first observed after the independent supervisor deadline.
                if completion_observed is not None and completion_observed > deadline:
                    timed_out = True
                if code is None and now >= deadline:
                    timed_out = True
                    if not termination_sent:
                        process.terminate()
                        termination_sent = True
                    elif now >= deadline + 3 and not kill_sent:
                        process.kill()
                        kill_sent = True
                if not selector.get_map() and code is not None:
                    break
                if now >= deadline + 8:
                    break
                for key, _ in selector.select(0.1):
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if chunk:
                        log.write(chunk)
                        log.flush()
                        sys.stdout.buffer.write(chunk)
                        sys.stdout.buffer.flush()  # Watched by the outer4MiB limit.
                    else:
                        selector.unregister(key.fileobj)
                        output_eof = True
            try:
                returncode = process.wait(timeout=1)
                reaped = True
                if completion_observed is None:
                    completion_observed = time.monotonic()
            except subprocess.TimeoutExpired:
                if observe_completion() is None:
                    process.kill()
                    kill_sent = True
                try:
                    returncode = process.wait(timeout=3)
                    reaped = True
                    if completion_observed is None:
                        completion_observed = time.monotonic()
                except subprocess.TimeoutExpired:
                    pass
            log.flush()
            os.fsync(log.fileno())
    finally:
        cleanup_error = None
        if process is not None:
            try:
                if observe_completion() is None:
                    process.terminate()
                    termination_sent = True
                    try:
                        returncode = process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        kill_sent = True
                        returncode = process.wait(timeout=3)
                else:
                    returncode = process.wait(timeout=1)
                reaped = True
                if completion_observed is None:
                    completion_observed = time.monotonic()
            except (OSError, subprocess.TimeoutExpired) as exc:
                cleanup_error = {"type": type(exc).__name__, "message": str(exc)}
            deadline_met = completion_observed is not None and completion_observed <= deadline
            if completion_observed is not None and not deadline_met:
                timed_out = True
            receipt = {"pid": process.pid, "child_timeout_seconds": limit, "timed_out": timed_out,
                       "termination_sent": termination_sent, "kill_sent": kill_sent,
                       "reaped": reaped, "returncode": returncode, "output_eof": output_eof,
                       "completion_observed_elapsed_seconds": (completion_observed - began
                                                                 if completion_observed is not None else None),
                       "deadline_met": deadline_met, "elapsed_seconds": time.monotonic() - began,
                       "cleanup_error": cleanup_error}
            _write(output / "reports/native-child-terminal.json", receipt)
        selector.close()
        if process is not None and process.stdout is not None:
            process.stdout.close()
    path = output / "reports/tests.json"
    if timed_out or not reaped or not deadline_met or not output_eof:
        # Keep the exact partial suite report unchanged. An interrupted atomic
        # report write may also have a valuable .tmp file; never overwrite it.
        partial = _json(_read(path)) if path.is_file() else _empty_results(source)
        _write(output / "reports/native-tests-incomplete.json",
               {"status": "timed_out" if timed_out and reaped else "observation-incomplete",
                "partial_report": partial, "termination": receipt})
        return 1
    if returncode != 0:
        return 1
    validate_results(_json(_read(path)), producer=source["producer"], execution=source["execution"])
    return 0


def _empty_results(source):
    return {"schema_version": 1, "status": "running", "producer": source["producer"],
            "execution": source["execution"], "require_native": True, "tests_run": 0,
            "selected_ids": list(EXPECTED_IDS), "started_ids": [], "success_ids": [],
            "failures": [], "errors": [], "skipped": [], "expected_failures": [],
            "unexpected_successes": [], "was_successful": False, "elapsed_seconds": 0.0,
            "child_timeout_seconds": 240}


def _suite(root, output, env):
    _require_guard(root, env, "tests")
    source = _source(root, _context(root, env))
    _recheck_runtime(root, output, env)
    if env.get("PV071_REQUIRE_NATIVE") != "1":
        raise ValueError("Native CI suite cannot permit optional bindings/skips")
    report = _empty_results(source)
    path = output / "reports/tests.json"
    _write(path, report)
    began = time.monotonic()

    class TrackingResult(unittest.TextTestResult):
        def save(self):
            report.update(tests_run=self.testsRun, elapsed_seconds=time.monotonic() - began,
                          failures=[[test.id(), detail] for test, detail in self.failures],
                          errors=[[test.id(), detail] for test, detail in self.errors],
                          skipped=[[test.id(), detail] for test, detail in self.skipped],
                          expected_failures=[[test.id(), detail] for test, detail in self.expectedFailures],
                          unexpected_successes=[test.id() for test in self.unexpectedSuccesses])
            _write(path, report, replace=True)

        def startTest(self, test):
            super().startTest(test)
            report["started_ids"].append(test.id())
            self.save()

        def addSuccess(self, test):
            super().addSuccess(test)
            report["success_ids"].append(test.id())
            self.save()

        def stopTest(self, test):
            super().stopTest(test)
            self.save()

    sys.path.insert(0, str(root / "tests"))
    loader = unittest.TestLoader()
    selected = loader.loadTestsFromNames(EXPECTED_IDS)
    if loader.errors or selected.countTestCases() != 10:
        report.update(status="failed", errors=[["loader", str(loader.errors)]])
        _write(path, report, replace=True)
        return 1
    result = unittest.TextTestRunner(verbosity=2, resultclass=TrackingResult).run(selected)
    report.update(status="completed", was_successful=result.wasSuccessful(), elapsed_seconds=time.monotonic() - began)
    _write(path, report, replace=True)
    validate_results(report, producer=source["producer"], execution=source["execution"])
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("orchestrate", "install", "tests", "_suite"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--child-timeout", type=int, default=240)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.out if args.out.is_absolute() else root / args.out
    if output.resolve() != (root / ".tools/pv071-native-ci-evidence").resolve():
        raise ValueError("CLI output differs from the reviewed CI location")
    env = _environment(dict(os.environ), root)
    if args.action == "orchestrate":
        try:
            context = _context(root, env)
        except Exception as exc:
            if output.exists() or output.is_symlink():
                raise ValueError("Existing CI checkpoint must be inspected, never overwritten") from exc
            for directory in ("summary", "reports", "logs"):
                (output / directory).mkdir(parents=True)
            _finish(output, "rejected", {}, {"type": type(exc).__name__, "message": str(exc),
                                            "traceback": traceback.format_exc()})
            return 1
        return run(root, output, context, env)
    if args.action == "install":
        _install(root, output, env)
        return 0
    if args.action == "tests":
        return _test_supervisor(root, output, env, args.child_timeout)
    return _suite(root, output, env)


if __name__ == "__main__":
    raise SystemExit(main())
