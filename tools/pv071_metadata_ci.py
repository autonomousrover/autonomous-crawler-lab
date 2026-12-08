"""Guarded, finite PV071 SOFTWARE-METADATA profile; no native imports here.

The public pure checks validate byte/schema bindings, not external authority.
Production obtains Git/provider/runtime observations itself. CLI has no injected
source, capacity, clock, process or native callback option.
"""
from copy import deepcopy
from datetime import datetime, timezone
import argparse
import fcntl
import gzip
import io
import hashlib
import importlib.metadata as metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
import urllib.request

PROFILE = "configs/mechanical-r2/pv071-metadata-profile.json"
PROFILE_SHA = "de0e2b94c00dfe1e87cb964fb2c412b16692b473d42d1f8c722b5f9b71311f44"
CONTROLLER = "tools/pv071_metadata_ci.py"
READER = "experiments/pv071_metadata_071.py"
WORKFLOW = ".github/workflows/mechanical-r2.yml"
LEGACY = "tools/pv071_native_ci.py"
LAUNCHER = "tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py"
INSTALLER = "tools/dispatch-mechanical-r2/install_native_python.py"
LOCK = "configs/mechanical-r2/cad-requirements-lock.txt"
REPOSITORY = "pwdel/autonomous-crawler-lab"
SCIENCE = 8388608
RESERVE = 131072
FIXED_CAPTURE = 8135680
INSTALL_LOG = 4194304
INSTALL_CONTROL = 524288
PHASES = ("metadata-install", "metadata-capture")
SHA = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
CREDIT = {key: False for key in ("observer_qualified", "native_operator_qualified", "target_case_credit",
                                "c00_control_credit", "hardware_validated", "vehicle_validated")}


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _json(raw):
    if type(raw) not in (bytes, str):
        raise ValueError("JSON must be bytes or text")
    def invalid(value):
        raise ValueError("Nonfinite JSON constant")
    try:
        value = json.loads(raw, object_pairs_hook=_pairs, parse_constant=invalid)
        def finite(item, depth=0):
            if depth > 100: raise ValueError("JSON depth exceeds finite profile")
            if type(item) is float and not math.isfinite(item): raise ValueError("Nonfinite JSON number")
            if type(item) is dict:
                for nested in item.values(): finite(nested, depth + 1)
            elif type(item) is list:
                for nested in item: finite(nested, depth + 1)
        finite(value)
        return value
    except RecursionError as error:
        raise ValueError("JSON nesting exceeds finite profile") from error


def _closed(value, keys, label):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("Partial or unknown " + label)


def _positive(value):
    return type(value) is int and value > 0


def _credit(value):
    if type(value) is not dict or set(value) != set(CREDIT) or any(value[k] is not False for k in CREDIT):
        raise ValueError("Metadata cannot grant qualification credit")


def _validate_profile(profile):
    if type(profile) is not dict or _sha(_canonical(profile)) != PROFILE_SHA:
        raise ValueError("Metadata profile changed without reviewed source revision")
    _credit(profile["credit"])
    return profile


def _read(path, limit):
    path = Path(path)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= limit:
            raise ValueError("File is not an owned bounded regular file")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        if len(raw) != before.st_size or len(raw) > limit or (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
            raise ValueError("Source changed during bounded read")
    return raw


def _relative(relative):
    if type(relative) is not str or not relative or Path(relative).is_absolute() or ".." in Path(relative).parts or "\\" in relative:
        raise ValueError("Unsafe owned relative path")
    return relative


def _file(root, relative):
    relative = _relative(relative)
    root = Path(root).resolve()
    path = root / relative
    if any(part.is_symlink() for part in [path, *path.parents] if part != root.parent):
        raise ValueError("Symlinked evidence/source path")
    if not path.resolve().is_relative_to(root):
        raise ValueError("Path escaped owner")
    return path


def _ref(out, relative, limit=SCIENCE):
    raw = _read(_file(out, relative), limit)
    return {"path": relative, "bytes": len(raw), "sha256": _sha(raw)}


def _verify_ref(out, ref, *, limit=SCIENCE):
    _closed(ref, ("path", "bytes", "sha256"), "FileRef")
    if type(ref["bytes"]) is not int or ref["bytes"] < 0 or not isinstance(ref["sha256"], str) or not SHA.fullmatch(ref["sha256"]):
        raise ValueError("Invalid FileRef")
    raw = _read(_file(out, ref["path"]), limit)
    if len(raw) != ref["bytes"] or _sha(raw) != ref["sha256"]:
        raise ValueError("Retained bytes differ from FileRef")
    return raw


def _profile(root):
    raw = _read(_file(root, PROFILE), 65536)
    if _sha(raw) != PROFILE_SHA:
        raise ValueError("Metadata profile bytes changed")
    return _validate_profile(_json(raw))


def _load_pinned(root, relative, pin):
    path = _file(root, relative)
    if _sha(_read(path, 1048576)) != pin["sha256"]:
        raise ValueError("Fixed Python source changed")
    name = "pv071_metadata_fixed_" + pin["sha256"][:16]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # Reviewed stdlib-only legacy/installer modules.
    return module


def _legacy(root):
    profile = _profile(root)
    return _load_pinned(root, LEGACY, profile["fixed_inputs"][LEGACY])


def _runtime(root, out, record):
    return _legacy(root)._runtime(Path(root), Path(out), record)


def forecast_metadata_budget(existing_control_bytes):
    if type(existing_control_bytes) is not int or existing_control_bytes < 0:
        raise ValueError("Existing control bytes must be a nonnegative integer")
    total = existing_control_bytes + FIXED_CAPTURE
    admitted = total <= SCIENCE
    return {"schema_version": 1, "admitted": admitted, "reason": None if admitted else "CONTROL_BASELINE_LIMIT",
            "science_limit_bytes": SCIENCE, "terminal_reserve_bytes": RESERVE,
            "existing_control_bytes": existing_control_bytes, "fixed_reserved_bytes": FIXED_CAPTURE,
            "total_reserved_bytes": total, "remaining_bytes": SCIENCE - total}


def validate_metadata_context(context, producer_files, profile):
    profile = _validate_profile(profile)
    _closed(context, profile["source_context_fields"], "external metadata context")
    for field in ("head", "github_sha", "producer_tree", "execution_tree"):
        if type(context[field]) is not str or not COMMIT.fullmatch(context[field]):
            raise ValueError("Invalid source revision")
    parents = context["parents"]
    if type(parents) is not list or len(parents) != 1 or type(parents[0]) is not str or not COMMIT.fullmatch(parents[0]):
        raise ValueError("Metadata B needs exactly one producer A")
    producer, execution = parents[0], context["head"]
    if producer == execution: raise ValueError("Execution cannot be its own producer")
    subject = "Characterize PV071 software metadata " + producer
    branch = "ci/pv071-metadata-" + producer
    if (context["repository"] != REPOSITORY or context["runner_environment"] != "github-hosted" or
            context["event_name"] != "push" or context["run_attempt"] != "1" or
            context["workflow_job_key"] != "metadata-profile" or context["tracked_clean"] is not True or
            context["ref"] != "refs/heads/" + branch or context["github_sha"] != execution or
            context["message"] != subject or context["changes"] != ["M\t" + WORKFLOW] or
            context["workflow_sha256"] != profile["workflow_template"]["sha256"] or
            type(context["runner_name"]) is not str or not context["runner_name"]):
        raise ValueError("Wrong immutable metadata push/source profile")
    if type(context["run_id"]) is not str or not re.fullmatch(r"[1-9][0-9]{0,19}", context["run_id"]):
        raise ValueError("Invalid provider run ID")
    event = context["event"]
    _closed(event, ("created", "deleted", "forced", "before", "after", "head_commit"), "push event")
    _closed(event["head_commit"], ("message",), "push head projection")
    if (event["created"] is not True or event["deleted"] is not False or event["forced"] is not False or
            event["before"] != "0" * 40 or event["after"] != execution or event["head_commit"]["message"] != subject):
        raise ValueError("Not a first-created immutable PUSH")
    expected = set(profile["fixed_inputs"]) | set(profile["external_execution_paths"])
    if type(producer_files) is not dict or set(producer_files) != expected or any(type(v) is not str or not SHA.fullmatch(v) for v in producer_files.values()):
        raise ValueError("Incomplete producer source closure")
    for path, pin in profile["fixed_inputs"].items():
        if producer_files[path] != pin["sha256"]:
            raise ValueError("Fixed producer dependency drift")
    for pin in (profile["fixture_recipe"], profile["workflow_template"]):
        if producer_files[pin["path"]] != pin["sha256"]:
            raise ValueError("Recipe/template source drift")
    if producer_files[PROFILE] != PROFILE_SHA:
        raise ValueError("Producer profile drift")
    bodies = []
    for name in ("provider_run_body", "provider_jobs_body"):
        raw = context[name]
        if type(raw) is not bytes or not 0 < len(raw) <= 65536:
            raise ValueError("Provider body unavailable or oversized")
        bodies.append(_json(raw))
    run, jobs = bodies
    if type(run) is not dict or type(jobs) is not dict:
        raise ValueError("Provider body must be an object")
    run_id = int(context["run_id"])
    # Project required discriminators; real API payload extras remain retained.
    if (type(run.get("id")) is not int or run["id"] != run_id or type(run.get("run_attempt")) is not int or
            run["run_attempt"] != 1 or run.get("head_sha") != execution or run.get("head_branch") != branch or
            run.get("event") != "push" or run.get("path") != WORKFLOW or
            type(run.get("repository")) is not dict or run["repository"].get("full_name") != REPOSITORY or
            run.get("status") != "in_progress" or "conclusion" not in run or run["conclusion"] is not None or
            type(jobs.get("total_count")) is not int or jobs["total_count"] != 1 or
            type(jobs.get("jobs")) is not list or len(jobs["jobs"]) != 1):
        raise ValueError("Provider run/job set does not bind this live execution")
    job = jobs["jobs"][0]
    if type(job) is not dict or not _positive(job.get("id")) or not _positive(job.get("runner_id")):
        raise ValueError("Missing actual numeric job/runner identity")
    job_id = job["id"]
    run_url = f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{run_id}"
    if (type(job.get("run_id")) is not int or job["run_id"] != run_id or type(job.get("run_attempt")) is not int or
            job["run_attempt"] != 1 or job.get("head_sha") != execution or job.get("name") != "metadata-profile" or
            job.get("status") != "in_progress" or "conclusion" not in job or job["conclusion"] is not None or
            job.get("runner_name") != context["runner_name"] or type(job.get("labels")) is not list or
            "ubuntu-24.04" not in job["labels"] or any(type(label) is not str for label in job["labels"]) or job.get("run_url") != run_url or
            job.get("url") != f"https://api.github.com/repos/{REPOSITORY}/actions/jobs/{job_id}" or
            job.get("html_url") != f"https://github.com/{REPOSITORY}/actions/runs/{run_id}/job/{job_id}"):
        raise ValueError("Provider job identity/owner/attempt mismatch")
    return {"schema_version": 1, "producer": producer, "execution": execution,
            "producer_tree": context["producer_tree"], "execution_tree": context["execution_tree"],
            "provider_run_id": run_id, "provider_job_id": job_id, "credit": dict(CREDIT)}


class _MetadataWriter:
    """One charged writer; no next preparation after unresolved/failed I/O."""
    def __init__(self, out, *, profile, science_limit_bytes=SCIENCE):
        self.profile = _validate_profile(profile)
        if type(science_limit_bytes) is not int or not RESERVE < science_limit_bytes <= SCIENCE:
            raise ValueError("Science limit may only tighten above fixed reserve")
        self.out = Path(out).resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        self.limit = science_limit_bytes
        self.state = "OPEN"
        self.pending = None
        self._install_reserved = False
        self._lock_fd = None
        self._acquire()
        try:
            self._files()  # Includes all prior/current/candidate bytes; rejects aliases.
            if (self.out / "summary/supervisor.json").exists() or any(p.name.endswith(".candidate") for p in self._files()):
                self.state = "POISONED"
        finally:
            self._release()

    def _acquire(self):
        if self._lock_fd is None:
            path = self.out / ".metadata-writer.lock"
            self._lock_fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            info = os.fstat(self._lock_fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                os.close(self._lock_fd); self._lock_fd = None
                raise ValueError("Unowned writer lock")
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX)

    def _release(self):
        if self._lock_fd is not None:
            descriptor, self._lock_fd = self._lock_fd, None
            fcntl.flock(descriptor, fcntl.LOCK_UN); os.close(descriptor)

    def _files(self):
        files = []
        for directory, dirs, names in os.walk(self.out, followlinks=False):
            parent = Path(directory)
            if parent == self.out and "toolchain" in dirs:
                tool = parent / "toolchain"
                if tool.is_symlink():
                    raise ValueError("Toolchain exclusion is not an owned directory")
                dirs.remove("toolchain")
            if any((parent / name).is_symlink() for name in dirs):
                raise ValueError("Symlinked owned evidence directory")
            for name in names:
                path = parent / name
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError("Unowned evidence alias")
                files.append(path)
        return files

    def audit(self):
        if (self.out / "summary/supervisor.json").exists():
            self.state = "POISONED"
        owned = sum(path.stat().st_size for path in self._files())
        pending = self.pending[0] if self.pending else None
        reserved = RESERVE + (self.pending[2] if self.pending and self.pending[3] == "external" else 0)
        return {"state": self.state, "owned_bytes": owned, "reserved_bytes": reserved,
                "terminal_reserve_bytes": RESERVE, "pending_path": pending}

    def reserve_installation(self):
        self._ready()
        needed = INSTALL_LOG + INSTALL_CONTROL + RESERVE
        admitted = self.audit()["owned_bytes"] + needed <= self.limit
        self._install_reserved = admitted
        return {"admitted": admitted, "reason": None if admitted else "INSTALL_OUTPUT_LIMIT", "reserved_bytes": needed}

    def _ready(self):
        if self.state == "POISONED" or self.pending:
            raise RuntimeError("Writer poisoned or candidate unresolved")
        if (self.out / "summary/supervisor.json").exists() or any(path.name.endswith(".candidate") for path in self._files()):
            self.state = "POISONED"
            raise RuntimeError("Another unresolved candidate poisons preparation")

    @staticmethod
    def _special(relative):
        if re.fullmatch(r"index(?:\.previous)?\.json", relative):
            return "index", 98304
        if re.fullmatch(r"status(?:\.previous)?\.json", relative):
            return "status", 4096
        if relative == "logs/metadata-install-dispatcher.log":
            return "install-log", INSTALL_LOG
        return None, None

    def _category_paths(self, category):
        result = []
        for path in self._files():
            relative = path.relative_to(self.out).as_posix()
            base = relative.removesuffix(".candidate")
            special, _ = self._special(base)
            if special or relative.startswith("objects/") or relative.startswith("summary/"):
                continue
            is_capture = ("metadata-capture" in relative or relative in
                          ("reports/capture-admission.json", "reports/metadata.json", "reports/metadata-supervisor.json", "logs/metadata-child.log"))
            if (category == "capture-control") == is_capture:
                result.append(path)
        return result

    @staticmethod
    def _capture_group(relative):
        if relative == "logs/metadata-child.log": return "child", 49152
        if relative == "logs/metadata-capture-dispatcher.log": return "dispatcher", 16384
        if re.fullmatch(r"logs/metadata-capture-(check|run)\.(stdout|stderr)", relative): return "pipes", 32768
        if re.fullmatch(r"reports/metadata-capture-(check|run)\.json", relative): return "protocol", 16384
        if relative in ("reports/capture-admission.json", "reports/metadata-supervisor.json", "reports/metadata-capture-intent.json",
                        "reports/metadata-capture-checkpoint.json", "reports/metadata.json"):
            return "receipts", 16384
        return None, None

    def _capacity(self, relative, raw, category):
        _relative(relative)
        if category not in self.profile["private_api"]["writer_categories"] or type(raw) is not bytes:
            raise ValueError("Unknown writer category/bytes")
        special, cap = self._special(relative)
        if special:
            if category != ("install-control" if special == "install-log" else "capture-control"):
                raise ValueError("Wrong category for fixed metadata path")
            if len(raw) > cap:
                raise ValueError("Fixed metadata path cap")
        elif category in ("metadata", "brep", "diagnostic-stream", "operation-status", "context"):
            caps = {"metadata": (66560, 65536), "brep": (33792, 32768), "diagnostic-stream": (67584, 65553),
                    "operation-status": (5120, 4096), "context": (33792, 32768)}
            stored_max, raw_max = caps[category]
            if not re.fullmatch(r"objects/[0-9a-f]{64}\.gz", relative) or len(raw) > stored_max or Path(relative).stem != _sha(raw):
                raise ValueError("Invalid scientific object path/stored cap")
            with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
                expanded = stream.read(raw_max + 1)
                if len(expanded) > raw_max or stream.read(1):
                    raise ValueError("Scientific object expanded cap")
        elif category == "terminal":
            if not relative.startswith("summary/") or len(raw) > RESERVE:
                raise ValueError("Terminal cap/path")
        else:
            maximum = INSTALL_CONTROL if category == "install-control" else 131072
            usage = sum(path.stat().st_size for path in self._category_paths(category))
            if usage + len(raw) > maximum:
                raise ValueError("Cumulative control envelope exceeded")
            group, group_cap = self._capture_group(relative)
            if category == "capture-control":
                if group is None: raise ValueError("Unknown closed capture-control path")
                if re.fullmatch(r"logs/metadata-capture-(check|run)\.(stdout|stderr)", relative) and len(raw) > 8192:
                    raise ValueError("Capture protocol channel cap")
                if re.fullmatch(r"reports/metadata-capture-(check|run)\.json", relative) and len(raw) > 8192:
                    raise ValueError("Capture parsed protocol cap")
                consumed = sum(path.stat().st_size for path in self._files()
                               if self._capture_group(path.relative_to(self.out).as_posix().removesuffix(".candidate"))[0] == group)
                if consumed + len(raw) > group_cap:
                    raise ValueError("Capture control partition exceeded")
            elif group is not None:
                raise ValueError("Capture path cannot borrow installation envelope")
        owned = self.audit()["owned_bytes"]
        terminal_used = sum(p.stat().st_size for p in self._files() if p.relative_to(self.out).parts[0] == "summary")
        maximum = self.limit if category == "terminal" else self.limit - max(0, RESERVE - terminal_used)
        if owned + len(raw) > maximum:
            raise ValueError("Global prewrite science/reserve cap")
        if category == "terminal" and terminal_used + len(raw) > RESERVE:
            raise ValueError("Terminal reservation exhausted")
        if category == "terminal" and relative != "summary/manifest.json" and not (self.out / "summary/manifest.json").exists() and terminal_used + len(raw) > RESERVE - 8192:
            raise ValueError("Nonmanifest terminal data must preserve compact parent headroom")

    def _target(self, relative):
        path = _file(self.out, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def prepare(self, relative_path, raw, *, category):
        if self.pending or self.state == "POISONED":
            raise RuntimeError("Writer poisoned or candidate unresolved")
        self._acquire()
        try:
            self._ready()
            self._capacity(relative_path, raw, category)
        except BaseException:
            self._release(); raise
        try:
            target = self._target(relative_path)
        except BaseException:
            self.state = "POISONED"; self._release(); raise
        if target.exists() and relative_path not in ("index.json", "status.json"):
            try:
                if relative_path.startswith("objects/") and _read(target, 67584) == raw:
                    return {"path": relative_path, "bytes": len(raw), "sha256": _sha(raw)}
                raise ValueError("Create-only evidence target already exists")
            finally:
                self._release()
        candidate = target.with_name(target.name + ".candidate")
        self.pending = (relative_path, raw, len(raw), "candidate", category)
        self.state = "PREPARED"
        try:
            with candidate.open("x+b") as stream:
                stream.write(raw); stream.flush(); stream.seek(0)
                if stream.read(len(raw) + 1) != raw:
                    raise OSError("Candidate readback mismatch")
                os.fsync(stream.fileno())
        except BaseException:
            self.state = "POISONED"
            self._release()
            raise
        return {"path": candidate.relative_to(self.out).as_posix(), "bytes": len(raw), "sha256": _sha(raw)}

    def commit(self):
        if self.state == "POISONED" or not self.pending or self.pending[3] != "candidate":
            raise RuntimeError("No healthy prepared candidate")
        relative, expected, _, _, category = self.pending
        try:
            target = self._target(relative); candidate = target.with_name(target.name + ".candidate")
            if _read(candidate, len(expected) + 1) != expected:
                raise OSError("Candidate changed before commit")
            if target.exists():
                if relative not in ("index.json", "status.json"):
                    raise OSError("Unexpected existing target")
                previous = target.with_name(target.stem + ".previous.json")
                os.replace(target, previous)
            os.replace(candidate, target)
            descriptor = os.open(target.parent, os.O_RDONLY)
            try: os.fsync(descriptor)
            finally: os.close(descriptor)
            result = _ref(self.out, relative)
            self.pending = None; self.state = "COMMITTED"
            self._release()
            return result
        except BaseException:
            self.state = "POISONED"
            self._release()
            raise

    def reserve_external(self, relative_path, expected, *, category):
        if self.pending or self.state == "POISONED":
            raise RuntimeError("Writer poisoned or candidate unresolved")
        self._acquire()
        try:
            self._ready(); self._capacity(relative_path, expected, category)
        except BaseException:
            self._release(); raise
        try:
            target = self._target(relative_path)
        except BaseException:
            self.state = "POISONED"; self._release(); raise
        if target.exists():
            self._release()
            raise ValueError("External source receipt target already exists")
        self.pending = (relative_path, expected, len(expected), "external", category)
        self.state = "PREPARED"
        return {"path": relative_path, "bytes": len(expected), "sha256": _sha(expected)}

    def commit_external(self):
        if self.state == "POISONED" or not self.pending or self.pending[3] != "external":
            raise RuntimeError("No reserved external receipt")
        relative, expected, _, _, _ = self.pending
        try:
            if _read(self._target(relative), len(expected) + 1) != expected:
                raise OSError("External receipt differs from exact reserved bytes")
            result = _ref(self.out, relative)
            self.pending = None; self.state = "COMMITTED"
            self._release()
            return result
        except BaseException:
            self.state = "POISONED"
            self._release()
            raise

    def _terminal(self, relative, raw):
        # Separate fixed sink remains usable after a poisoned ordinary writer.
        self._acquire()
        try:
            self._capacity(relative, raw, "terminal")
            path = self._target(relative)
            with path.open("x+b") as stream:
                stream.write(raw); stream.flush(); stream.seek(0)
                if stream.read(len(raw) + 1) != raw:
                    raise OSError("Terminal readback mismatch")
                os.fsync(stream.fileno())
            return _ref(self.out, relative)
        finally:
            self._release()

    def write_terminal(self, raw):
        if type(raw) is not bytes or len(raw) > RESERVE - 8192:
            raise ValueError("Child failure record must preserve compact parent-manifest headroom")
        return self._terminal("summary/failure.json", raw)


def _put(out, profile, relative, raw, category):
    writer = _MetadataWriter(out, profile=profile)
    result = writer.prepare(relative, raw, category=category)
    if result["path"].endswith(".candidate"):
        return writer.commit()
    return result


def _store(out, profile, relative, record, category="install-control"):
    return _put(out, profile, relative, _canonical(record), category)


def _state_root(env):
    return Path(env.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "autonomousrover-dispatch"


def _environment(root, env):
    result = {k: v for k, v in env.items() if not k.startswith("PYTHON") and k != "RUNNER_TOOL_CACHE"}
    result.update(_profile(root)["runtime"]["threads"])
    result.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PV071_REQUIRE_NATIVE="1",
                  GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                  PV071_NATIVE_SOURCE_CLOSURE=str(Path(root) / "configs/mechanical-r2/pv071-native-ci-closure.json"))
    return result


def _git(root, *args, raw=False):
    git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    git_env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    completed = subprocess.run(["git", *args], cwd=root, env=git_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    if len(completed.stdout) > 1048576 or len(completed.stderr) > 8192:
        raise ValueError("Git source receipt exceeds bounded source domain")
    return completed.stdout if raw else completed.stdout.decode().strip()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class _ProviderReadError(ValueError):
    def __init__(self, body, url, reason):
        super().__init__(reason)
        self.body, self.url = body, url


def _public_body(url):
    prefix = "https://api.github.com/repos/" + REPOSITORY + "/actions/runs/"
    if not url.startswith(prefix):
        raise ValueError("Unknown public provider route")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                                                   "Accept-Encoding": "identity", "User-Agent": "pv071-metadata-ci"})
    try:
        with opener.open(request, timeout=15) as response:
            body = response.read(65537)
            if response.status != 200 or response.geturl() != url or response.headers.get("Content-Encoding", "identity") != "identity" or len(body) > 65536:
                raise _ProviderReadError(body[:65536], url, "Provider response incomplete/oversized")
    except _ProviderReadError:
        raise
    except Exception:
        raise _ProviderReadError(b"", url, "Public provider transport unavailable") from None
    return body


def _context_from_bodies(root, env, run_body, jobs_body):
    root = Path(root).resolve(); profile = _profile(root)
    row = _git(root, "rev-list", "--parents", "-n", "1", "HEAD").split()
    if len(row) != 2:
        raise ValueError("Metadata execution must have one producer parent")
    head, parent = row
    event_raw = _json(_read(Path(env["GITHUB_EVENT_PATH"]), 1048576))
    event = {k: event_raw.get(k) for k in ("created", "deleted", "forced", "before", "after")}
    event["head_commit"] = {"message": event_raw.get("head_commit", {}).get("message")}
    files = {}
    for path in set(profile["fixed_inputs"]) | set(profile["external_execution_paths"]):
        current = _read(_file(root, path), 1048576)
        size = _git(root, "cat-file", "-s", parent + ":" + path)
        if not size.isdecimal() or int(size) != len(current):
            raise ValueError("Producer source size differs before bounded Git read")
        producer_raw = _git(root, "show", parent + ":" + path, raw=True)
        if current != producer_raw:
            raise ValueError("Current source differs from immutable producer A")
        files[path] = _sha(producer_raw)
    if _git(root, "show", parent + ":" + profile["workflow_template"]["path"], raw=True) != _read(_file(root, WORKFLOW), 65536):
        raise ValueError("Execution workflow differs from A's metadata template")
    context = {"repository": env["GITHUB_REPOSITORY"], "runner_environment": env.get("RUNNER_ENVIRONMENT"),
               "runner_name": env.get("RUNNER_NAME"), "workflow_job_key": env.get("GITHUB_JOB"),
               "event_name": env["GITHUB_EVENT_NAME"], "run_id": env["GITHUB_RUN_ID"], "run_attempt": env["GITHUB_RUN_ATTEMPT"],
               "ref": env["GITHUB_REF"], "github_sha": env["GITHUB_SHA"], "head": head, "parents": [parent],
               "producer_tree": _git(root, "rev-parse", parent + "^{tree}"), "execution_tree": _git(root, "rev-parse", head + "^{tree}"),
               "message": _git(root, "log", "-1", "--format=%s"),
               "changes": _git(root, "diff-tree", "--no-commit-id", "--name-status", "-r", head).splitlines(),
               "tracked_clean": not bool(_git(root, "status", "--porcelain", "--untracked-files=no")),
               "workflow_sha256": _sha(_read(_file(root, WORKFLOW), 65536)), "event": event,
               "provider_run_body": run_body, "provider_jobs_body": jobs_body}
    return context, files


def _metadata_context(root, env):
    run_id = env.get("GITHUB_RUN_ID", "")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", run_id):
        raise ValueError("Invalid actual provider run ID")
    url = f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{run_id}"
    return _context_from_bodies(root, env, _public_body(url), _public_body(url + "/attempts/1/jobs?per_page=100&page=1"))


def _invoke_dispatch(argv, *, cwd, env):
    # Bounded pipes; the packaged launcher remains the 720s process supervisor.
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    streams = {process.stdout: bytearray(), process.stderr: bytearray()}
    selector = selectors.DefaultSelector(); limited = False
    for stream in streams: selector.register(stream, selectors.EVENT_READ)
    try:
        while selector.get_map():
            for key, _ in selector.select(0.1):
                chunk = os.read(key.fileobj.fileno(), 8193)
                if not chunk:
                    selector.unregister(key.fileobj); continue
                buffer = streams[key.fileobj]; remaining = 8192 - len(buffer)
                buffer.extend(chunk[:max(0, remaining)])
                if len(chunk) > remaining:
                    limited = True; process.terminate()
            if limited:
                break
        try: code = process.wait(timeout=10 if limited else None)
        except subprocess.TimeoutExpired:
            process.kill(); code = process.wait(timeout=3)
    finally:
        selector.close()
        for stream in streams: stream.close()
    result = subprocess.CompletedProcess(argv, code, bytes(streams[process.stdout]), bytes(streams[process.stderr]))
    result.output_limited = limited
    return result


def _external_ref(path):
    path = Path(path); info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > INSTALL_LOG:
        return {"path": str(path), "bytes": info.st_size, "sha256": None}
    raw = _read(path, INSTALL_LOG)
    return {"path": str(path), "bytes": len(raw), "sha256": _sha(raw)}


def _metadata_phase(root, out, env, phase, command, *, invoke=None):
    root, out = Path(root).resolve(), Path(out).resolve()
    if phase not in PHASES or type(command) is not list or not command or any(type(x) is not str or not x for x in command):
        raise ValueError("Unknown metadata phase/command")
    profile = _profile(root); run_id = env.get("GITHUB_RUN_ID", "")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", run_id): raise ValueError("Invalid phase run ID")
    job_id = "pv071-native-ci-" + run_id + "-" + phase
    result = {"status": "failed", "reason": None, "phase": phase, "dispatcher_job_id": job_id,
              "checkpoint_ref": None, "log_ref": None, "external_ref": None}
    category = "install-control" if phase == "metadata-install" else "capture-control"
    intent = {"phase": phase, "job_id": job_id, "state_root": str(_state_root(env)),
              "child_command": command, "run_attempted": True}
    call = _invoke_dispatch if invoke is None else invoke
    for action in ("check", "run"):
        argv = [sys.executable, "-B", str(root / LAUNCHER), action, "--workspace", str(root), "--policy", str(root / profile["policy_path"])]
        if action == "run":
            # Durable before invocation: absence of a later checkpoint is UNKNOWN,
            # never evidence that the run was not attempted.
            _store(out, profile, "reports/" + phase + "-intent.json", intent, category)
            argv += ["--job-id", job_id, "--", *command]
        completed = call(argv, cwd=root, env=env)
        overflow = bool(getattr(completed, "output_limited", False))
        for channel in ("stdout", "stderr"):
            raw = getattr(completed, channel) or b""
            if type(raw) is not bytes: raise ValueError("Dispatcher protocol must be bytes")
            if len(raw) > 8192: overflow = True
            _put(out, profile, "logs/" + phase + "-" + action + "." + channel, raw[:8192], category)
        if overflow:
            result.update(status="hold", reason="CHANNEL_OUTPUT_LIMIT")
            checkpoint = _state_root(env) / "jobs" / job_id / "checkpoint.json"
            if checkpoint.is_file(): result["external_ref"] = _external_ref(checkpoint)
            return result
        response = _json(completed.stdout)
        _store(out, profile, "reports/" + phase + "-" + action + ".json", response, category)
        if action == "check":
            if completed.returncode or response.get("status") != "ready":
                result.update(status="denied", reason="ADMISSION_DENIED"); return result
            if response.get("policy") != profile["policy"] or response.get("state_root") != str(_state_root(env)):
                raise ValueError("Check differs from actual shared policy/state")
            continue
        expected = _state_root(env) / "jobs" / job_id / "checkpoint.json"
        if type(response.get("checkpoint")) is not str or Path(response["checkpoint"]).resolve() != expected.resolve():
            raise ValueError("Unowned shared checkpoint")
        if expected.stat().st_size > 8192:
            result.update(status="hold", reason="CHANNEL_OUTPUT_LIMIT", external_ref=_external_ref(expected)); return result
        saved_raw = _read(expected, 8192); saved = _json(saved_raw)
        if (saved != response or saved.get("workspace") != str(root) or saved.get("policy") != profile["policy"] or
                saved.get("command") != command or saved.get("job_id") != job_id):
            raise ValueError("Shared terminal source/command/workspace/policy mismatch")
        result["checkpoint_ref"] = _put(out, profile, "reports/" + phase + "-checkpoint.json", saved_raw, category)
        log = expected.with_name("output.log")
        maximum = INSTALL_LOG if phase == "metadata-install" else 16384
        if log.stat().st_size > maximum:
            result.update(status="hold", reason="CHANNEL_OUTPUT_LIMIT", external_ref=_external_ref(log)); return result
        result["log_ref"] = _put(out, profile, "logs/" + phase + "-dispatcher.log", _read(log, maximum), category)
        if completed.returncode or saved.get("status") != "succeeded" or type(saved.get("exit_code")) is not int or saved["exit_code"] != 0:
            result.update(status="failed", reason=saved.get("reason") or "GUARDED_PHASE_FAILED"); return result
        result["status"] = "succeeded"
    return result


class _SpoolRetentionFailure(OSError):
    def __init__(self, facts):
        super().__init__("Metadata stdout retention failed; terminal-only")
        self.facts = facts


def _terminal_append(out, profile, relative, raw):
    """Append a bounded terminal JSON line after poison, never ordinary data."""
    writer = _MetadataWriter(out, profile=profile)
    writer._acquire()
    try:
        writer._capacity(relative, raw, "terminal")
        path = writer._target(relative)
        previous = _read(path, RESERVE) if path.exists() else b""
        with path.open("a+b") as stream:
            stream.write(raw); stream.flush(); stream.seek(0)
            if stream.read(RESERVE + 1) != previous + raw:
                raise OSError("Terminal stream readback mismatch")
            os.fsync(stream.fileno())
    finally:
        writer._release()


def _append_control(out, profile, relative, chunk, maximum):
    writer = None; stage = "spool-entry"
    try:
        if type(chunk) is not bytes: raise ValueError("Stream chunk is not bytes")
        writer = _MetadataWriter(out, profile=profile)
        writer._acquire(); writer._ready()
        path = writer._target(relative)
        stage = "prefix-read"
        previous = _read(path, maximum) if path.exists() else b""
        if len(previous) + len(chunk) > maximum:
            raise ValueError("Stream cap exceeded before append")
        writer._capacity(relative, chunk, "capture-control")
        with path.open("a+b") as stream:
            stage = "append-write"
            stream.write(chunk); stream.flush(); stream.seek(0)
            stage = "append-readback"
            if stream.read(maximum + 1) != previous + chunk:
                raise OSError("Stream append readback mismatch")
            stage = "append-fsync"
            os.fsync(stream.fileno())
    except BaseException as error:
        if writer is not None: writer.state = "POISONED"
        prefix = None
        try: prefix = _ref(out, relative, maximum)
        except (OSError, ValueError): pass
        facts = {"stage": stage, "error_type": type(error).__name__,
                 "prefix_ref": prefix, "prefix_observation": "readable; durability unknown" if prefix else "unknown",
                 "output_complete": False, "ordinary_writes_forbidden": True}
        marker = {"schema_version": 1, "event": "stdout-retention-failure", "retention_failure": True,
                  "facts": facts, "credit": dict(CREDIT)}
        try:
            sink = writer if writer is not None else _MetadataWriter(out, profile=profile)
            sink._terminal("summary/supervisor.json", _canonical(marker))
        except BaseException:
            # Even if no payload fits, a zero-byte reserved terminal marker
            # fences later writers. If its persistence also fails, record unknown.
            facts["terminal_persistence"] = "unknown/failed"
            try:
                marker_path = Path(out) / "summary/supervisor.json"
                marker_path.parent.mkdir(parents=True, exist_ok=True)
                with marker_path.open("xb") as marker_file:
                    marker_file.flush(); os.fsync(marker_file.fileno())
            except (OSError, ValueError):
                pass
        raise _SpoolRetentionFailure(facts) from error
    finally:
        if writer is not None: writer._release()


def _supervise_metadata(root, out, env, *, command):
    profile = _profile(root); out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    began = time.monotonic(); deadline = began + 240
    process = None; selector = selectors.DefaultSelector()
    observed = None; term = kill = reaped = eof = False
    timed_out = overflow = failed = False; returncode = None; written = 0
    retention_failure = None
    relative = "logs/metadata-child.log"
    # Empty file is itself a charged, durable available-empty log.
    _put(out, profile, relative, b"", "capture-control")
    try:
        process = subprocess.Popen(command, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        selector.register(process.stdout, selectors.EVENT_READ)
        while True:
            code = process.poll()
            if code is not None and observed is None: observed = time.monotonic()
            now = time.monotonic()
            if observed is not None and observed > deadline: timed_out = True
            if code is None and now >= deadline:
                timed_out = True
                if not term: process.terminate(); term = True
                elif now >= deadline + 3 and not kill: process.kill(); kill = True
            if code is not None and not selector.get_map(): break
            if now >= deadline + 8: break
            for key, _ in selector.select(0.1):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if chunk:
                    allowed = min(len(chunk), max(0, 49152 - written))
                    if allowed: _append_control(out, profile, relative, chunk[:allowed], 49152); written += allowed
                    if allowed < len(chunk):
                        overflow = True
                        if process.poll() is None and not term: process.terminate(); term = True
                else:
                    selector.unregister(key.fileobj); eof = True
    except _SpoolRetentionFailure as error:
        failed = True; retention_failure = error.facts
    except BaseException:
        failed = True
    finally:
        if process is not None:
            try:
                if process.poll() is None:
                    if not term: process.terminate(); term = True
                    try: returncode = process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill(); kill = True; returncode = process.wait(timeout=3)
                else: returncode = process.wait(timeout=1)
                reaped = True
                if observed is None: observed = time.monotonic()
            except (OSError, subprocess.TimeoutExpired):
                reaped = False
            if observed is not None and observed > deadline: timed_out = True
            if process.stdout is not None: process.stdout.close()
        selector.close()
    status = "output_limit" if overflow else "timed_out" if timed_out else "completed" if not failed and reaped and returncode == 0 and eof else "failed"
    try: log_ref = _ref(out, relative, 49152)
    except (OSError, ValueError): log_ref = None
    report = {"status": status, "child_timeout_seconds": 240, "elapsed_seconds": time.monotonic() - began,
              "completion_observed_seconds": observed - began if observed is not None else None,
              "returncode": returncode, "term_sent": term, "kill_sent": kill, "reaped": reaped,
              "stdout_eof": eof, "log_ref": log_ref, "output_complete": not failed and not overflow and eof and log_ref is not None}
    if retention_failure is not None:
        # The first terminal line preserves the append failure/prefix; this line
        # adds actual termination/reap/EOF observations. No ordinary write follows.
        report["status"] = "failed"
        try:
            _terminal_append(out, profile, "summary/supervisor.json", _canonical({
                "schema_version": 1, "event": "final-supervisor-observation", "retention_failure": True,
                "facts": retention_failure, "supervisor": report, "credit": dict(CREDIT)}))
        except (OSError, ValueError, RuntimeError):
            pass  # Return failure; terminal persistence is explicitly unestablished.
    else:
        try:
            _store(out, profile, "reports/metadata-supervisor.json", report, "capture-control")
        except (OSError, ValueError, RuntimeError):
            report["status"] = "failed"
            _terminal_append(out, profile, "summary/supervisor.json", _canonical({
                "schema_version": 1, "event": "supervisor-receipt-retention-failure", "retention_failure": True,
                "supervisor": report, "credit": dict(CREDIT)}))
    sys.stdout.write(_canonical({"metadata_child_status": report["status"], "log_bytes": written, "reaped": reaped, "stdout_eof": eof}).decode())
    sys.stdout.flush()  # Compact owned forwarding only; never the native log.
    return report


def _persistence_sources(root, out, record):
    _runtime(root, out, record)
    executable = Path(sys.executable).resolve()
    if executable != (Path(out) / "toolchain/venv/bin/python").resolve():
        raise ValueError("Current Python is not the exact private executable")
    origins = {}
    venv = (Path(out) / "toolchain/venv").resolve()
    for name, expected in record["pins"].items():
        distribution = metadata.distribution(name)
        origin = Path(distribution.locate_file("")).resolve()
        if metadata.version(name) != expected or not origin.is_relative_to(venv):
            raise ValueError("Package metadata origin/version outside private venv")
        origins[name] = str(origin)
    distribution = metadata.distribution("build123d")
    path = Path(distribution.locate_file("build123d/persistence.py")).resolve()
    if not path.is_relative_to(venv): raise ValueError("Persistence source outside private venv")
    raw = _read(path, 4610)
    expected = _profile(root)["runtime_python_sources"]["build123d.persistence"]
    if len(raw) != expected["source_bytes"] or _sha(raw) != expected["sha256"]:
        raise ValueError("Installed persistence source differs from immutable source pin")
    return {"schema_version": 1, "python_executable": str(executable), "package_origins": origins,
            "persistence": {"path": str(path), "bytes": len(raw), "sha256": _sha(raw), "distribution": "build123d", "version": record["pins"]["build123d"]}}


def _authenticate_child(root, out, env, phase):
    root, out = Path(root).resolve(), Path(out).resolve(); profile = _profile(root)
    if root != Path(__file__).resolve().parents[1] or out != root / ".tools/pv071-metadata-evidence":
        raise ValueError("Child paths differ from reviewed source/output locations")
    legacy = _legacy(root); legacy._require_guard(root, env, phase)
    auth = _json(_read(out / "reports/source-authentication.json", 16384))
    _closed(auth, ("schema_version", "source_ref", "provider_run_ref", "provider_jobs_ref", "provider_transport_refs", "producer_files"), "source authentication envelope")
    if auth["schema_version"] != 1: raise ValueError("Wrong authentication version")
    parent_raw = _verify_ref(out, auth["source_ref"], limit=8192)
    if auth["source_ref"]["path"] != "reports/source.json": raise ValueError("Wrong parent source path")
    run_raw = _verify_ref(out, auth["provider_run_ref"], limit=65536)
    jobs_raw = _verify_ref(out, auth["provider_jobs_ref"], limit=65536)
    context, files = _context_from_bodies(root, env, run_raw, jobs_raw)
    source = validate_metadata_context(context, files, profile)
    if files != auth["producer_files"] or _canonical(source) != parent_raw:
        raise ValueError("Current immutable source/provider identity differs from retained parent")
    if type(auth["provider_transport_refs"]) is not list or len(auth["provider_transport_refs"]) != 2:
        raise ValueError("Provider transport receipts missing")
    base_url = f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{source['provider_run_id']}"
    for ref, body, url in zip(auth["provider_transport_refs"], (run_raw, jobs_raw),
                              (base_url, base_url + "/attempts/1/jobs?per_page=100&page=1")):
        transport = _json(_verify_ref(out, ref, limit=2048))
        _closed(transport, profile["provider_identity"]["http_transport_fields"], "provider transport")
        if (transport["url"] != url or transport["status"] != 200 or transport["complete"] is not True or
                transport["error"] is not None or transport["bytes"] != len(body) or transport["sha256"] != _sha(body) or
                type(transport["observed_at"]) is not str):
            raise ValueError("Provider transport/body binding changed")
    if phase == "metadata-install": return profile, source, None
    if phase != "metadata-capture": raise ValueError("Unknown child phase")
    record = _json(_read(out / "reports/runtime.json", 65536))
    legacy._recheck_runtime(root, out, env)
    sources = _persistence_sources(root, out, record)
    if sources != _json(_read(out / "reports/runtime-sources.json", 32768)):
        raise ValueError("Actual runtime source origins changed")
    admission = _json(_read(out / "reports/capture-admission.json", 16384))
    _closed(admission, ("schema_version", "baseline_bytes", "baseline_files", "forecast"), "capture admission")
    if admission["schema_version"] != 1 or admission["forecast"] != forecast_metadata_budget(admission["baseline_bytes"]) or not admission["forecast"]["admitted"]:
        raise ValueError("Capture baseline was not admitted")
    if type(admission["baseline_files"]) is not list or sum(ref["bytes"] for ref in admission["baseline_files"]) != admission["baseline_bytes"]:
        raise ValueError("Baseline inventory accounting differs")
    for ref in admission["baseline_files"]: _verify_ref(out, ref)
    owned = _MetadataWriter(out, profile=profile).audit()["owned_bytes"]
    # Only the reserved future-control allowance may exist before native import.
    if owned > admission["baseline_bytes"] + 131072 or owned + FIXED_CAPTURE - 131072 > SCIENCE:
        raise ValueError("Pre-native capture overhead exceeds reserved control envelope")
    return profile, source, record


def _install(root, out, env):
    profile, _, _ = _authenticate_child(root, out, env, "metadata-install")
    writer = _MetadataWriter(out, profile=profile)
    if not writer.reserve_installation()["admitted"]: raise ValueError("INSTALL_OUTPUT_LIMIT")
    installer = _load_pinned(root, INSTALLER, profile["fixed_inputs"][INSTALLER])
    tools = out / "toolchain"; tools.mkdir(exist_ok=False)
    prefix = tools / "Python/3.11.15/x64"
    expected = {k: v for k, v in profile["private_runtime_source"].items() if k != "prefix_relative"}
    expected.update(expected_prefix=str(prefix), library_directory=str((prefix / "lib").resolve()))
    expected_raw = (json.dumps(expected, indent=2, sort_keys=True) + "\n").encode()
    writer.reserve_external("reports/native-runtime-source.json", expected_raw, category="install-control")
    child_env = _environment(root, env)
    python, identity = installer.native_python(child_env, tools, out / "reports")
    writer.commit_external()
    _store(out, profile, "reports/native-python.json", {"executable": str(python), **identity})
    child_env = installer.loader_environment(prefix, child_env)
    venv = tools / "venv"
    subprocess.run([str(python), "-I", "-m", "venv", str(venv)], cwd=root, env=child_env, check=True)
    executable = venv / "bin/python"
    installer.runtime_identity(executable, prefix, child_env, venv=venv)
    subprocess.run([str(executable), "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
                    "--only-binary=:all:", "--no-deps", "-r", str(root / LOCK)], cwd=root, env=child_env, check=True)
    subprocess.run([str(executable), "-m", "pip", "check"], cwd=root, env=child_env, check=True)
    # A pinned private interpreter performs the runtime receipt/provenance probe.
    subprocess.run([str(executable), "-B", str(root / CONTROLLER), "runtime", "--root", str(root), "--out", str(out)],
                   cwd=root, env=child_env, check=True)


def _record_runtime(root, out, env):
    profile, _, _ = _authenticate_child(root, out, env, "metadata-install")
    legacy = _legacy(root); installer = _load_pinned(root, INSTALLER, profile["fixed_inputs"][INSTALLER])
    tools = out / "toolchain"; prefix = tools / "Python/3.11.15/x64"
    identity = installer.runtime_identity(sys.executable, prefix, env, venv=tools / "venv")
    record = {"schema_version": 1, "python": __import__("platform").python_version(), "system": __import__("platform").system(),
              "machine": __import__("platform").machine(), "lock_sha256": profile["fixed_inputs"][LOCK]["sha256"],
              "pins": {name: metadata.version(name) for name in legacy._pins(root)},
              "threads": {key: env.get(key) for key in profile["runtime"]["threads"]}, "runtime_identity": identity,
              "toolchain_path": str(tools), "toolchain_bytes": legacy._toolchain_bytes(tools),
              "scratch_accounting": "dispatcher-owned TMPDIR only; retained toolchain reported separately"}
    _runtime(root, out, record)
    _store(out, profile, "reports/runtime.json", record)
    _store(out, profile, "reports/runtime-sources.json", _persistence_sources(root, out, record))


def _validate_capture_result(root, out, profile, source_ref, *, synthetic_transport=False):
    raw = _read(out / profile["capture_result_path"], 8192); result = _json(raw)
    _closed(result, profile["capture_result_fields"], "metadata result")
    if type(result["schema_version"]) is not int or result["schema_version"] != 1 or result["status"] != "diagnostics-recorded": raise ValueError("Metadata is incomplete")
    _credit(result["credit"])
    if (result["source_ref"] != source_ref or result["profile_ref"] != _ref(root, PROFILE, 65536) or
            result["runtime_ref"] != _ref(out, "reports/runtime.json", 65536) or
            result["capture_ids"] != [x["id"] for x in profile["capture_roster"]] or
            result["operation_ids"] != [x["operation_id"] for x in profile["operations"]] or
            result["stream_ids"] != [x["operation_id"] + "." + kind for x in profile["operations"] for kind in ("errors", "warnings")]):
        raise ValueError("Source/runtime/finite output identity differs")
    for field, allowed in (("warning_owners", result["operation_ids"]), ("unavailable_capture_ids", result["capture_ids"])):
        if type(result[field]) is not list or len(set(result[field])) != len(result[field]) or any(x not in allowed for x in result[field]):
            raise ValueError("Unknown/duplicate incomplete output identity")
    if result["index_ref"]["path"] != "index.json": raise ValueError("Wrong index path")
    _closed(result["context_ref"], ("path", "bytes", "sha256", "raw_bytes", "raw_sha256"), "context ObjectRef")
    index_raw = _verify_ref(out, result["index_ref"], limit=98304); index = _json(index_raw)
    _closed(index, profile["index_fields"], "metadata index")
    if index["schema_version"] != 1 or type(index["objects"]) is not list or len(index["objects"]) > 151:
        raise ValueError("Metadata index size/version differs")
    seen = set(); context_raw = None; indexed_rows = {}
    object_buffers = {}; capture_records = {}; operation_records = {}
    for row in index["objects"]:
        _closed(row, profile["wire_fields"]["index_row"], "object index row")
        if (any(type(row[k]) is not int or row[k] < 0 for k in ("gzip_bytes", "raw_bytes")) or
                any(type(row[k]) is not str or not SHA.fullmatch(row[k]) for k in ("gzip_sha256", "raw_sha256")) or
                type(row["object_id"]) is not str or len(row["object_id"]) > 64 or
                (row["capture_id"] is not None and (type(row["capture_id"]) is not str or len(row["capture_id"]) > 64))):
            raise ValueError("Invalid typed index row")
        if len(_canonical(row)) > 512 or row["path"] in seen: raise ValueError("Index row cap/replay")
        seen.add(row["path"]); indexed_rows[row["path"]] = row
        if row["object_id"] != Path(row["path"]).stem:
            raise ValueError("Index object ID is not its content-addressed stem")
        caps = {"metadata": (66560, 65536), "brep": (33792, 32768), "diagnostic-stream": (67584, 65553),
                "operation-status": (5120, 4096), "context": (33792, 32768)}
        if row["kind"] not in caps or not re.fullmatch(r"objects/[0-9a-f]{64}\.gz", row["path"]):
            raise ValueError("Unknown indexed object")
        stored_cap, raw_cap = caps[row["kind"]]
        stored = _read(out / row["path"], stored_cap)
        if len(stored) != row["gzip_bytes"] or _sha(stored) != row["gzip_sha256"] or Path(row["path"]).stem != _sha(stored):
            raise ValueError("Indexed stored bytes changed")
        with gzip.GzipFile(fileobj=io.BytesIO(stored), mode="rb") as stream:
            expanded = stream.read(raw_cap + 1)
            if len(expanded) > raw_cap or stream.read(1): raise ValueError("Indexed expanded cap")
        if len(expanded) != row["raw_bytes"] or _sha(expanded) != row["raw_sha256"]:
            raise ValueError("Indexed raw bytes changed")
        object_buffers[row["path"]] = {"raw": expanded, "stored": stored}
        object_ref = {"path": row["path"], "bytes": row["gzip_bytes"], "sha256": row["gzip_sha256"],
                      "raw_bytes": row["raw_bytes"], "raw_sha256": row["raw_sha256"]}
        if row["kind"] == "metadata":
            record = _json(expanded)
            if record.get("capture_id") in capture_records: raise ValueError("Replayed retained capture")
            capture_records[record.get("capture_id")] = {"ref": object_ref, "record": record}
        elif row["kind"] == "operation-status":
            record = _json(expanded)
            if record.get("operation_id") in operation_records: raise ValueError("Replayed retained owner")
            operation_records[record.get("operation_id")] = {"ref": object_ref, "record": record}
        if row["path"] == result["context_ref"]["path"]:
            expected_ref = {"path": row["path"], "bytes": row["gzip_bytes"], "sha256": row["gzip_sha256"],
                            "raw_bytes": row["raw_bytes"], "raw_sha256": row["raw_sha256"]}
            if row["kind"] != "context" or result["context_ref"] != expected_ref:
                raise ValueError("Wrong context kind/reference")
            context_raw = expanded
    if context_raw != _verify_ref(out, source_ref, limit=8192):
        raise ValueError("Retained context differs from parent source bytes")
    streams = []
    captures = [capture_records[cid] for cid in result["capture_ids"]]
    operations = [operation_records[oid] for oid in result["operation_ids"]]
    for wrapped in operations:
        construction = capture_records[wrapped["record"]["result_capture"]]["record"]["source_recipe"]["construction"]
        _closed(construction, ("method", "shape_access_reason", "shape_access", "stream_records"), "retained owning Shape provenance")
        if construction["method"] not in ("actual-owning-Shape", "synthetic-owning-Shape-fixture") or type(construction["stream_records"]) is not list or len(construction["stream_records"]) != 2:
            raise ValueError("Full same-owner retained stream facts are missing")
        streams.extend(construction["stream_records"])
    auth = _json(_read(out / "reports/source-authentication.json", 16384))
    reader = _load_pinned(root, READER, {"sha256": auth["producer_files"][READER]})
    packet = {"schema_version": 1, "profile_ref": result["profile_ref"], "source_ref": result["context_ref"],
              "captures": captures, "operations": operations, "streams": streams, "objects": object_buffers, "credit": dict(CREDIT)}
    roles = {}; owners = {}
    def role(ref, kind, capture_id=None):
        roles.setdefault(ref["path"], set()).add(kind)
        if capture_id is not None: owners.setdefault(ref["path"], set()).add(capture_id)
    role(packet["source_ref"], "context")
    for wrapped in captures:
        record = wrapped["record"]; role(wrapped["ref"], "metadata", record["capture_id"])
        if record["brep_ref"] is not None: role(record["brep_ref"], "brep", record["capture_id"])
    for wrapped in operations: role(wrapped["ref"], "operation-status")
    for stream in streams: role(stream["ref"], "diagnostic-stream")
    if set(roles) != set(indexed_rows): raise ValueError("Index and retained role graph differ")
    for path, kinds in roles.items():
        row = indexed_rows[path]
        if kinds != {row["kind"]} or (row["kind"] in ("metadata", "brep") and row["capture_id"] not in owners.get(path, set())) or (row["kind"] not in ("metadata", "brep") and row["capture_id"] is not None):
            raise ValueError("Index role/capture owner differs from full retained graph")
    validated = reader._validate_metadata_packet(packet, profile)
    if not synthetic_transport:
        predicate = getattr(reader, "_require_complete_diagnostics", None)
        if not callable(predicate): raise ValueError("Shared production readiness predicate missing")
        readiness = predicate(packet, profile)
        if readiness.get("status") != "diagnostics-recorded": raise ValueError("Native diagnostic readiness HOLD")
    if (validated["capture_ids"] != result["capture_ids"] or validated["operation_ids"] != result["operation_ids"] or
            validated["warning_owners"] != result["warning_owners"] or validated["unavailable_capture_ids"] != result["unavailable_capture_ids"]):
        raise ValueError("Retained full graph differs from child receipt")
    if result["warning_owners"] != ["QEMPTY"] or result["unavailable_capture_ids"]:
        raise ValueError("Metadata observations require source interpretation HOLD")
    return result


class _ProductionHold(ValueError):
    pass


def _cleanup_observations(out, *, synthetic_transport=False):
    """Run intent is independent of a checkpoint; unknown is never NOT_STARTED."""
    observations = []
    for phase in PHASES:
        intent_path = Path(out) / "reports" / (phase + "-intent.json")
        attempted = intent_path.is_file()
        entry = {"phase": phase, "run_attempted": attempted, "process_group": None,
                 "group_observation": "not-started" if not attempted else "unknown",
                 "scratch_path": None, "scratch_observation": "not-started" if not attempted else "unknown",
                 "complete": not attempted, "state": "NOT_STARTED" if not attempted else "HOLD"}
        if not attempted:
            observations.append(entry); continue
        try:
            intent = _json(_read(intent_path, 8192))
            if intent.get("run_attempted") is not True or intent.get("phase") != phase:
                raise ValueError("Run intent malformed")
            entry["shared_checkpoint"] = str(Path(intent["state_root"]) / "jobs" / intent["job_id"] / "checkpoint.json")
            entry["dispatcher_job_id"] = intent["job_id"]
            path = Path(out) / "reports" / (phase + "-checkpoint.json")
            if not path.is_file():
                entry["reason"] = "Run attempted; no bounded retained terminal checkpoint"
                observations.append(entry); continue
            record = _json(_read(path, 8192))
            group, scratch = record.get("process_group"), record.get("scratch_path")
            entry.update(process_group=group, scratch_path=scratch)
            if synthetic_transport:
                entry.update(group_observation="synthetic-unverified", scratch_observation="synthetic-unverified",
                             complete=False, state="SYNTHETIC_NOT_ATTESTED")
                observations.append(entry); continue
            if _positive(group):
                try: os.killpg(group, 0)
                except ProcessLookupError: entry["group_observation"] = "absent"
                except (PermissionError, OSError): entry["group_observation"] = "unknown"
                else: entry["group_observation"] = "present"
            if type(scratch) is str and type(record.get("checkpoint")) is str:
                scratch_path = Path(scratch)
                if scratch_path.parent == Path(record["checkpoint"]).parent and scratch_path.name.startswith("scratch-"):
                    try:
                        info = scratch_path.lstat()
                        entry["scratch_observation"] = "present" if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode) else "unsafe"
                    except FileNotFoundError: entry["scratch_observation"] = "absent"
                    except OSError: entry["scratch_observation"] = "unknown"
                else: entry["scratch_observation"] = "unsafe"
            errors = [key for key in ("cleanup_error", "checkpoint_error", "reservation_error") if key in record]
            entry["recorded_cleanup_errors"] = errors
            entry["complete"] = entry["group_observation"] == "absent" and entry["scratch_observation"] == "absent" and not errors
            entry["state"] = "PASS" if entry["complete"] else "HOLD"
            entry["observed_at"] = datetime.now(timezone.utc).isoformat()
        except (OSError, ValueError, KeyError, TypeError):
            entry.update(complete=False, state="HOLD", reason="Run attempted; cleanup observations unavailable")
        observations.append(entry)
    return observations


def _require_production_terminals(root, out, env, profile, phase_receipts):
    if [row["phase"] for row in phase_receipts] != list(PHASES):
        raise _ProductionHold("PRODUCTION_PHASE_RECEIPTS_HOLD")
    for phase, receipt in zip(PHASES, phase_receipts):
        _closed(receipt, profile["private_api"]["phase_result_fields"], "production phase receipt")
        if receipt["status"] != "succeeded" or receipt["external_ref"] is not None:
            raise _ProductionHold("PRODUCTION_PHASE_RECEIPTS_HOLD")
        raw = _verify_ref(out, receipt["checkpoint_ref"], limit=8192)
        record = _json(raw)
        job_id = "pv071-native-ci-" + env["GITHUB_RUN_ID"] + "-" + phase
        expected = _state_root(env) / "jobs" / job_id / "checkpoint.json"
        mode = "install" if phase == "metadata-install" else "capture"
        python = sys.executable if phase == "metadata-install" else str(out / "toolchain/venv/bin/python")
        expected_command = [python, "-B", str(root / CONTROLLER), mode, "--root", str(root), "--out", str(out)]
        if (receipt["phase"] != phase or receipt["dispatcher_job_id"] != job_id or
                receipt["checkpoint_ref"]["path"] != "reports/" + phase + "-checkpoint.json" or
                receipt["log_ref"]["path"] != "logs/" + phase + "-dispatcher.log" or
                record.get("command") != expected_command or record.get("job_id") != job_id or record.get("checkpoint") != str(expected) or
                record.get("workspace") != str(root) or record.get("policy") != profile["policy"] or
                record.get("status") != "succeeded" or type(record.get("exit_code")) is not int or record["exit_code"] != 0 or
                record.get("reason") is not None or not _positive(record.get("process_group")) or _read(expected, 8192) != raw):
            raise _ProductionHold("PRODUCTION_SHARED_TERMINAL_HOLD")
        for key in ("started_at", "finished_at"):
            if type(record.get(key)) not in (int, float) or not math.isfinite(record[key]):
                raise _ProductionHold("PRODUCTION_SHARED_TIME_HOLD")
        if record["finished_at"] < record["started_at"]:
            raise _ProductionHold("PRODUCTION_SHARED_TIME_HOLD")
        log = _verify_ref(out, receipt["log_ref"], limit=INSTALL_LOG if phase == "metadata-install" else 16384)
        if _read(expected.with_name("output.log"), INSTALL_LOG if phase == "metadata-install" else 16384) != log:
            raise _ProductionHold("PRODUCTION_SHARED_LOG_HOLD")
        intent = _json(_read(out / "reports" / (phase + "-intent.json"), 8192))
        if intent.get("run_attempted") is not True or intent.get("child_command") != record.get("command"):
            raise _ProductionHold("PRODUCTION_RUN_ATTEMPT_HOLD")
    supervisor = _json(_read(out / "reports/metadata-supervisor.json", 8192))
    _closed(supervisor, profile["nested_fields"]["supervisor"], "actual supervisor receipt")
    if (supervisor["status"] != "completed" or type(supervisor["child_timeout_seconds"]) is not int or
            supervisor["child_timeout_seconds"] != 240 or type(supervisor["returncode"]) is not int or supervisor["returncode"] != 0 or
            any(supervisor[key] is not True for key in ("reaped", "stdout_eof", "output_complete")) or
            any(supervisor[key] is not False for key in ("term_sent", "kill_sent"))):
        raise _ProductionHold("PRODUCTION_SUPERVISOR_HOLD")
    elapsed, observed = supervisor["elapsed_seconds"], supervisor["completion_observed_seconds"]
    if (type(elapsed) not in (int, float) or type(observed) not in (int, float) or
            not math.isfinite(elapsed) or not math.isfinite(observed) or not 0 <= observed <= 240 or
            not observed <= elapsed <= 248):
        raise _ProductionHold("PRODUCTION_SUPERVISOR_DEADLINE_HOLD")
    if supervisor["log_ref"]["path"] != "logs/metadata-child.log":
        raise _ProductionHold("PRODUCTION_SUPERVISOR_LOG_HOLD")
    _verify_ref(out, supervisor["log_ref"], limit=49152)
    cleanup = _cleanup_observations(out)
    if len(cleanup) != 2 or any(not row["run_attempted"] or not row["complete"] for row in cleanup):
        raise _ProductionHold("PRODUCTION_CLEANUP_HOLD")


def _finish(out, profile, status, reason, source_ref=None, *, phase_receipts=None,
            synthetic_transport=False, production_verified=False):
    out = Path(out); phase_receipts = list(phase_receipts or [])
    files = {}
    for directory in ("reports", "logs", "summary"):
        for path in sorted((out / directory).rglob("*")):
            if path.is_file() and path.name not in ("manifest.json", "transport.json"):
                relative = path.relative_to(out).as_posix()
                try: files[relative] = _ref(out, relative)
                except (OSError, ValueError): files[relative] = {"path": relative, "bytes": None, "sha256": None, "observation": "unknown"}
    for relative in ("index.json", "index.previous.json", "index.json.candidate", "status.json", "status.previous.json", "status.json.candidate"):
        if (out / relative).is_file(): files[relative] = _ref(out, relative)
    cleanup = _cleanup_observations(out, synthetic_transport=synthetic_transport)
    attempted = [row for row in cleanup if row["run_attempted"]]
    cleanup_gate = ("SYNTHETIC_NOT_ATTESTED" if synthetic_transport else
                    "NOT_STARTED" if not attempted else "PASS" if all(row["complete"] for row in attempted) else "HOLD")
    if status == "diagnostics-recorded" and not synthetic_transport and (not production_verified or
            len(attempted) != 2 or cleanup_gate != "PASS"):
        status, reason = "hold", "PRODUCTION_COMPLETION_HOLD"
    phases = [{key: row[key] for key in ("phase", "status", "reason", "dispatcher_job_id", "external_ref")}
              for row in phase_receipts]
    # Even when a phase raises before returning, the durable intent preserves the
    # original shared handle. Never mistake an unreturned receipt for no launch.
    for row in cleanup:
        if row["run_attempted"] and row["phase"] not in [item["phase"] for item in phases]:
            phases.append({"phase": row["phase"], "status": "unknown", "reason": "Run attempted; receipt unavailable",
                           "dispatcher_job_id": row.get("dispatcher_job_id"),
                           "external_ref": {"path": row.get("shared_checkpoint"), "bytes": None, "sha256": None}})
    body = {"schema_version": 1, "status": status, "reason": reason, "source_ref": source_ref, "reports": files,
            "phase_receipts": phases, "external_evidence_durability": "runner-only unless copied and independently promoted",
            "cleanup": cleanup, "cleanup_gate": cleanup_gate,
            "evidence_kind": "synthetic/schema-only" if synthetic_transport else "production-software-metadata",
            "native_readiness_checked": not synthetic_transport and production_verified,
            "production_completion": not synthetic_transport and production_verified and status == "diagnostics-recorded",
            "credit": dict(CREDIT)}
    raw = _canonical(body); writer = _MetadataWriter(out, profile=profile)
    if len(raw) > 8192:
        # Reference the complete bounded table from the same existing terminal
        # reservation; this is not another capture-control/scientific slot.
        ledger_raw = _canonical({"schema_version": 1, "reports": files, "phase_receipts": phases, "cleanup": cleanup, "credit": dict(CREDIT)})
        try:
            ledger = writer._terminal("summary/control-references.json", ledger_raw)
            body["reports"] = {"terminal_reference_table": ledger}
            body["cleanup"] = {"evidence_ref": ledger}
        except (OSError, ValueError):
            body["status"], body["reason"] = "hold", "TERMINAL_REFERENCE_CAPACITY_HOLD"
            body["production_completion"] = False
            body["reports"] = {"complete_table_sha256": _sha(ledger_raw), "complete_table_bytes": len(ledger_raw),
                               "table_persistence": "unknown; original owned files preserved"}
            body["cleanup"] = {"state": cleanup_gate}
        raw = _canonical(body)
    if len(raw) > 8192: raise ValueError("Compact manifest target exceeded")
    manifest = writer._terminal("summary/manifest.json", raw)
    return {"schema_version": 1, "status": body["status"], "reason": body["reason"], "source_ref": source_ref,
            "manifest_ref": manifest, "credit": dict(CREDIT)}


def run_metadata_profile(root, out, env, *, invoke=None):
    root, out = Path(root).resolve(), Path(out).resolve(); profile = _profile(root); source_ref = None
    writer = _MetadataWriter(out, profile=profile)
    phase_receipts = []; synthetic_transport = invoke is not None; production_verified = False
    def finish(status, reason, selected_source=None):
        return _finish(out, profile, status, reason, selected_source, phase_receipts=phase_receipts,
                       synthetic_transport=synthetic_transport, production_verified=production_verified)
    try:
        if invoke is None and out != root / ".tools/pv071-metadata-evidence":
            raise ValueError("Production OUT differs from reviewed profile location")
        if not writer.reserve_installation()["admitted"]:
            return finish("denied", "INSTALL_OUTPUT_LIMIT")
        context, producer_files = _metadata_context(root, env)
        for key, relative in (("provider_run_body", "reports/provider-run.json"), ("provider_jobs_body", "reports/provider-jobs.json")):
            value = context.get(key)
            if type(value) is bytes and len(value) <= 65536: _put(out, profile, relative, value, "install-control")
        try: source = validate_metadata_context(context, producer_files, profile)
        except (ValueError, KeyError, TypeError):
            return finish("rejected", "SOURCE_CONTEXT_INVALID")
        source_ref = _store(out, profile, "reports/source.json", source)
        base_url = f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{source['provider_run_id']}"
        transport_refs = []
        for body_key, relative, url in (("provider_run_body", "reports/provider-run-http.json", base_url),
                                        ("provider_jobs_body", "reports/provider-jobs-http.json", base_url + "/attempts/1/jobs?per_page=100&page=1")):
            body = context[body_key]
            transport_refs.append(_store(out, profile, relative, {"url": url, "status": 200,
                "observed_at": datetime.now(timezone.utc).isoformat(), "bytes": len(body), "sha256": _sha(body),
                "complete": True, "error": None}))
        _store(out, profile, "reports/source-authentication.json", {"schema_version": 1, "source_ref": source_ref,
               "provider_run_ref": _ref(out, "reports/provider-run.json", 65536),
               "provider_jobs_ref": _ref(out, "reports/provider-jobs.json", 65536), "provider_transport_refs": transport_refs,
               "producer_files": producer_files})
        child_env = _environment(root, env)
        command = [sys.executable, "-B", str(root / CONTROLLER), "install", "--root", str(root), "--out", str(out)]
        phase = _metadata_phase(root, out, child_env, "metadata-install", command, invoke=invoke)
        phase_receipts.append(phase)
        if phase["status"] != "succeeded": return finish(phase["status"], phase["reason"], source_ref)
        try:
            runtime_record = _json(_read(out / "reports/runtime.json", 65536))
            _runtime(root, out, runtime_record)
        except (ValueError, KeyError, OSError): return finish("failed", "RUNTIME_INVALID", source_ref)
        # Complete install evidence stays in place even when this denies capture.
        baseline = _MetadataWriter(out, profile=profile)
        baseline_files = [_ref(out, p.relative_to(out).as_posix()) for p in sorted(baseline._files())]
        baseline_bytes = sum(ref["bytes"] for ref in baseline_files)
        forecast = forecast_metadata_budget(baseline_bytes)
        if not forecast["admitted"]: return finish("denied", "CONTROL_BASELINE_LIMIT", source_ref)
        _store(out, profile, "reports/capture-admission.json", {"schema_version": 1, "baseline_bytes": baseline_bytes,
               "baseline_files": baseline_files, "forecast": forecast}, "capture-control")
        installer = _load_pinned(root, INSTALLER, profile["fixed_inputs"][INSTALLER])
        capture_env = installer.loader_environment(Path(runtime_record["runtime_identity"]["base_prefix"]), child_env)
        command = [str(out / "toolchain/venv/bin/python"), "-B", str(root / CONTROLLER), "capture", "--root", str(root), "--out", str(out)]
        phase = _metadata_phase(root, out, capture_env, "metadata-capture", command, invoke=invoke)
        phase_receipts.append(phase)
        if phase["status"] != "succeeded": return finish(phase["status"], phase["reason"], source_ref)
        if not synthetic_transport:
            _require_production_terminals(root, out, capture_env, profile, phase_receipts)
        _validate_capture_result(root, out, profile, source_ref, synthetic_transport=synthetic_transport)
        production_verified = not synthetic_transport
        return finish("diagnostics-recorded", None, source_ref)
    except _ProductionHold as error:
        return finish("hold", str(error), source_ref)
    except _ProviderReadError as error:
        try:
            _put(out, profile, "reports/provider-incomplete.bin", error.body, "install-control")
            _store(out, profile, "reports/provider-incomplete-http.json", {"url": error.url, "status": None,
                   "observed_at": datetime.now(timezone.utc).isoformat(), "bytes": len(error.body), "sha256": _sha(error.body),
                   "complete": False, "error": "Public provider identity unavailable or body incomplete"})
        except (OSError, ValueError, RuntimeError): pass
        return finish("rejected", "PROVIDER_IDENTITY_UNAVAILABLE", source_ref)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        return finish("failed", "CONTROLLER_FAILED", source_ref)


def _metadata_transport(full_artifact, terminal, *, promoted=None):
    keys = ("artifact_id", "artifact_bytes", "artifact_sha256", "run_id", "job_id", "producer", "execution", "index_ref", "retention_days")
    for record in (full_artifact, terminal):
        _closed(record, keys, "provider artifact")
        if any(not _positive(record[k]) for k in ("artifact_id", "artifact_bytes", "run_id", "job_id")) or type(record["retention_days"]) is not int or record["retention_days"] != 14:
            raise ValueError("Invalid provider artifact identity/count")
        if type(record["artifact_sha256"]) is not str or not SHA.fullmatch(record["artifact_sha256"]) or any(type(record[k]) is not str or not COMMIT.fullmatch(record[k]) for k in ("producer", "execution")):
            raise ValueError("Invalid provider digest/source")
        _closed(record["index_ref"], ("path", "bytes", "sha256"), "artifact index reference")
        index = record["index_ref"]
        if (index["path"] != "index.json" or type(index["bytes"]) is not int or index["bytes"] < 0 or
                type(index["sha256"]) is not str or not SHA.fullmatch(index["sha256"])):
            raise ValueError("Invalid artifact index FileRef")
    if any(full_artifact[k] != terminal[k] for k in ("run_id", "job_id", "producer", "execution", "index_ref")):
        raise ValueError("Artifacts belong to different execution/index")
    if promoted is not None:
        raise ValueError("Durable promotion requires its separately reviewed verifier; caller flags cannot attest it")
    return {"state": "provider-only", "artifact_id": full_artifact["artifact_id"], "artifact_sha256": full_artifact["artifact_sha256"],
            "local_download_allowed": terminal["artifact_bytes"] <= 262144, "promotion_verified": False, "credit": dict(CREDIT)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("orchestrate", "install", "runtime", "capture", "transport"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--artifact-id")
    parser.add_argument("--artifact-digest")
    args = parser.parse_args(argv); root, out = args.root.resolve(), args.out.resolve(); env = dict(os.environ)
    if args.mode == "orchestrate":
        result = run_metadata_profile(root, out, env)
        print(_canonical(result).decode(), end="")
        return 0 if result["status"] == "diagnostics-recorded" else 1
    if args.mode == "install": _install(root, out, env); return 0
    if args.mode == "runtime": _record_runtime(root, out, env); return 0
    if args.mode == "capture":
        _authenticate_child(root, out, env, "metadata-capture")
        command = [sys.executable, "-B", str(root / READER), "capture", "--root", str(root), "--out", str(out),
                   "--source-receipt", str(out / "reports/source.json")]
        report = _supervise_metadata(root, out, env, command=command)
        return 0 if report["status"] == "completed" else 1
    # Upload action returns identity/digest, not ZIP size. Never invent its size or durability.
    profile = _profile(root); source = _json(_read(out / "reports/source.json", 8192))
    digest = (args.artifact_digest or "").removeprefix("sha256:")
    if not args.artifact_id or not re.fullmatch(r"[1-9][0-9]*", args.artifact_id) or not SHA.fullmatch(digest):
        raise ValueError("Upload action did not return an artifact identity/digest")
    _MetadataWriter(out, profile=profile)._terminal("summary/transport.json", _canonical({"schema_version": 1, "state": "provider-only",
           "artifact_id": int(args.artifact_id), "artifact_sha256": digest, "artifact_bytes": None,
           "provider_run_id": source["provider_run_id"], "provider_job_id": source["provider_job_id"],
           "producer": source["producer"], "execution": source["execution"], "local_download_allowed": False,
           "promotion_verified": False, "size_observation": "not returned by upload action; inspect actual provider ZIP size before retrieval",
           "credit": dict(CREDIT)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
