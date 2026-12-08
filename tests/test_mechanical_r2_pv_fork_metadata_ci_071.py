"""Test-first, stdlib-only PV071 software-metadata boundaries.

All source/runtime/packet/process fixtures below are SYNTHETIC. Wire acceptance
cannot attest a provider, native binding, geometry, capacity or target fit.
No real child, network, installer, native package or CAD operation is used.
"""
from copy import deepcopy
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = "tools/pv071_metadata_ci.py"
READER = "experiments/pv071_metadata_071.py"
PROFILE = "configs/mechanical-r2/pv071-metadata-profile.json"
TEMPLATE = "configs/mechanical-r2/pv071-metadata-workflow.yml"
WORKFLOW = ".github/workflows/mechanical-r2.yml"
PRODUCER, EXECUTION = "a" * 40, "b" * 40
PTREE, ETREE = "c" * 40, "d" * 40
RUN_ID, JOB_ID = 900000001, 900000002
REPOSITORY = "pwdel/autonomous-crawler-lab"
PERSISTENCE_SHA = "46710a5031bd65c8a33d4d91a90205fb9628e13341643235f2c3b352f2a68951"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_ref(path, raw):
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def load_subject(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class SyntheticSelector:
    """Pure selector fixture; every readiness/read event is synthetic."""
    def __init__(self):
        self.keys = {}

    def register(self, stream, events, data=None):
        key = SimpleNamespace(fileobj=stream, fd=stream.fileno(), events=events, data=data)
        self.keys[key.fd] = key
        return key

    def unregister(self, stream):
        return self.keys.pop(stream.fileno())

    def get_map(self):
        return self.keys

    def select(self, timeout=None):
        return [(key, key.events) for key in self.keys.values()]

    def close(self):
        self.keys.clear()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class MetadataCIContractTests(unittest.TestCase):
    def setUp(self):
        # Every method must explicitly FAIL here before an absent import/skip.
        self.assertTrue((ROOT / CONTROLLER).is_file(),
                        "071 metadata controller is unimplemented; explicit hosted RED expected")
        self.assertTrue((ROOT / READER).is_file(),
                        "071 metadata reader is unimplemented; explicit hosted RED expected")
        self.subject = load_subject(CONTROLLER, "pv071_metadata_ci_contract_subject")
        self.reader = load_subject(READER, "pv071_metadata_reader_contract_subject")
        for name in ("validate_metadata_context", "forecast_metadata_budget", "run_metadata_profile",
                     "_metadata_phase", "_MetadataWriter", "_supervise_metadata", "_metadata_transport", "_runtime"):
            self.assertTrue(callable(getattr(self.subject, name, None)), "missing metadata API: " + name)
        self.assertTrue(callable(getattr(self.reader, "capture_metadata", None)))
        self.assertTrue(callable(getattr(self.reader, "_validate_metadata_packet", None)))
        self.profile = json.loads((ROOT / PROFILE).read_bytes())
        self.assertEqual(self.profile["fixture_recipe"], file_ref(
            "tests/test_mechanical_r2_pv_fork_metadata_ci_071.py", Path(__file__).read_bytes()))
        self.work = Path(self.enterContext(TemporaryDirectory())) / "checkout"
        self.work.mkdir()
        for relative, pin in self.profile["fixed_inputs"].items():
            raw = (ROOT / relative).read_bytes()
            self.assertEqual(file_ref(relative, raw), pin)
            target = self.work / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        for relative in (CONTROLLER, READER, PROFILE, TEMPLATE, "tests/test_mechanical_r2_pv_fork_metadata_ci_071.py"):
            target = self.work / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        (self.work / WORKFLOW).parent.mkdir(parents=True, exist_ok=True)
        (self.work / WORKFLOW).write_bytes((ROOT / TEMPLATE).read_bytes())
        self.out = self.work / ".tools/metadata-fixture"
        self.env = {"GITHUB_RUN_ID": str(RUN_ID), "GITHUB_RUN_ATTEMPT": "1",
                    "GITHUB_REPOSITORY": REPOSITORY, "GITHUB_JOB": "metadata-profile",
                    "RUNNER_NAME": "synthetic-hosted-runner", "RUNNER_ENVIRONMENT": "github-hosted",
                    "XDG_STATE_HOME": str(self.work / "shared-user-state")}
        self.context, self.producer_files = self.source_context()

    def source_context(self, *, run_id=RUN_ID, job_id=JOB_ID):
        """Structurally eligible SYNTHETIC bytes, not authenticated Git/provider evidence."""
        branch = "ci/pv071-metadata-" + PRODUCER
        run_url = f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{run_id}"
        run = {"id": run_id, "run_attempt": 1, "head_sha": EXECUTION, "head_branch": branch,
               "event": "push", "path": WORKFLOW, "repository": {"full_name": REPOSITORY},
               "status": "in_progress", "conclusion": None}
        job = {"id": job_id, "run_id": run_id, "run_attempt": 1, "head_sha": EXECUTION,
               "name": "metadata-profile", "status": "in_progress", "conclusion": None,
               "runner_id": 1001, "runner_name": "synthetic-hosted-runner", "labels": ["ubuntu-24.04"],
               "url": f"https://api.github.com/repos/{REPOSITORY}/actions/jobs/{job_id}",
               "run_url": run_url,
               "html_url": f"https://github.com/{REPOSITORY}/actions/runs/{run_id}/job/{job_id}"}
        pins = {name: pin["sha256"] for name, pin in self.profile["fixed_inputs"].items()}
        pins.update({name: sha((self.work / name).read_bytes())
                     for name in self.profile["external_execution_paths"]})
        context = {"repository": REPOSITORY, "runner_environment": "github-hosted", "runner_name": job["runner_name"],
                   "workflow_job_key": "metadata-profile", "event_name": "push", "run_id": str(run_id),
                   "run_attempt": "1", "ref": "refs/heads/" + branch, "github_sha": EXECUTION,
                   "head": EXECUTION, "parents": [PRODUCER], "producer_tree": PTREE, "execution_tree": ETREE,
                   "message": "Characterize PV071 software metadata " + PRODUCER,
                   "changes": ["M\t" + WORKFLOW], "tracked_clean": True,
                   "workflow_sha256": sha((self.work / WORKFLOW).read_bytes()),
                   "event": {"created": True, "deleted": False, "forced": False, "before": "0" * 40,
                             "after": EXECUTION, "head_commit": {"message": "Characterize PV071 software metadata " + PRODUCER}},
                   "provider_run_body": canonical(run), "provider_jobs_body": canonical({"total_count": 1, "jobs": [job]})}
        return context, pins

    def validate_source(self, context=None, pins=None):
        return self.subject.validate_metadata_context(
            self.context if context is None else context,
            self.producer_files if pins is None else pins, self.profile)

    def runtime_record(self):
        pins = dict(line.split("==", 1) for line in
                    (self.work / "configs/mechanical-r2/cad-requirements-lock.txt").read_text().splitlines())
        base = self.out / "toolchain/Python/3.11.15/x64"
        return {"schema_version": 1, "python": "3.11.15", "system": "Linux", "machine": "x86_64",
                "lock_sha256": self.profile["fixed_inputs"]["configs/mechanical-r2/cad-requirements-lock.txt"]["sha256"],
                "pins": pins, "threads": self.profile["runtime"]["threads"],
                "runtime_identity": {"version": "3.11.15", "prefix": str(self.out / "toolchain/venv"),
                                     "base_prefix": str(base), "mapped_libpython": str(base / "lib/libpython3.11.so.1.0"),
                                     "pip": "synthetic-observed-version"},
                "toolchain_path": str(self.out / "toolchain"), "toolchain_bytes": 1234,
                "scratch_accounting": "dispatcher-owned TMPDIR only; retained toolchain reported separately"}

    def phase_fixture(self, *, denied=False, log=b"synthetic guarded child log\n", wrong_workspace=False):
        calls = []
        def invoke(argv, *, cwd, env):
            argv = list(map(str, argv)); calls.append(argv)
            self.assertEqual(Path(cwd), self.work)
            action = argv[3]
            if action == "check":
                response = {"status": "denied" if denied else "ready", "active_jobs": [],
                            "policy": self.profile["policy"], "reasons": ["synthetic denial"] if denied else [],
                            "state_root": str(Path(self.env["XDG_STATE_HOME"]) / "autonomousrover-dispatch")}
                return subprocess.CompletedProcess(argv, 2 if denied else 0, canonical(response), b"")
            self.assertEqual(action, "run")
            job_id = argv[argv.index("--job-id") + 1]
            command = argv[argv.index("--") + 1:]
            state = Path(env["XDG_STATE_HOME"]) / "autonomousrover-dispatch/jobs" / job_id
            state.mkdir(parents=True)
            checkpoint = state / "checkpoint.json"
            response = {"schema_version": 1, "job_id": job_id, "status": "succeeded", "checkpoint": str(checkpoint),
                        "workspace": str(self.work / "wrong" if wrong_workspace else self.work),
                        "command": command, "exit_code": 0, "scratch_path": str(state / "scratch-fixture"),
                        "reason": None, "policy": self.profile["policy"], "process_group": 12345,
                        "started_at": 1.0, "finished_at": 2.0}
            checkpoint.write_bytes(canonical(response)); (state / "output.log").write_bytes(log)
            return subprocess.CompletedProcess(argv, 0, canonical(response), b"")
        return Mock(side_effect=invoke), calls

    def orchestration_fixture(self, *, wrong_runtime=False, over_baseline=False):
        """A synthetic child-process transport; no real interpreter/native execution."""
        guarded, calls = self.phase_fixture()
        install_env = None
        def invoke(argv, *, cwd, env):
            nonlocal install_env
            argv = list(map(str, argv))
            if argv[3] == "run":
                job_id = argv[argv.index("--job-id") + 1]
                reports = self.out / "reports"; reports.mkdir(parents=True, exist_ok=True)
                source_path = reports / "source.json"
                self.assertTrue(source_path.is_file(), "public source gate must persist its receipt before installation")
                if job_id.endswith("-metadata-install"):
                    install_env = dict(env)
                    record = self.runtime_record()
                    # Only an empty lib directory for the real pure loader helper;
                    # no fake interpreter/binary, installation or native import.
                    (Path(record["runtime_identity"]["base_prefix"]) / "lib").mkdir(parents=True, exist_ok=True)
                    if wrong_runtime:
                        record["pins"]["build123d"] = "0.12.0"
                    (reports / "runtime.json").write_bytes(canonical(record))
                    if over_baseline:
                        (reports / "retained-install-control.bin").write_bytes(b"i" * 252929)
                else:
                    self.assertTrue(job_id.endswith("-metadata-capture"))
                    self.assertFalse(wrong_runtime or over_baseline, "invalid install state must prevent capture")
                    self.assertTrue((reports / "runtime.json").is_file())
                    runtime = json.loads((reports / "runtime.json").read_bytes())
                    installer = load_subject("tools/dispatch-mechanical-r2/install_native_python.py", "pv071_metadata_loader_regression_installer")
                    expected_env = installer.loader_environment(Path(runtime["runtime_identity"]["base_prefix"]), install_env)
                    self.assertEqual(env, expected_env, "private capture must receive the validated pinned loader environment")
                    self.assertEqual(env["XDG_STATE_HOME"], install_env["XDG_STATE_HOME"])
                    self.assertTrue(all(env[name] == "1" for name in self.profile["runtime"]["threads"]))
                    self.assertEqual(env["PV071_REQUIRE_NATIVE"], "1")
                    self.assertNotIn("RUNNER_TOOL_CACHE", env)
                    packet = self.packet(source_receipt=source_path.read_bytes())
                    self.assertEqual(packet["objects"][packet["source_ref"]["path"]]["raw"], source_path.read_bytes())
                    validated = self.reader._validate_metadata_packet(packet, self.profile)
                    refs = {}; kinds = {}; capture_ids = {}
                    for wrapped in packet["captures"]:
                        record = wrapped["record"]; cid = record["capture_id"]
                        for ref, kind in ((wrapped["ref"], "metadata"), (record["brep_ref"], "brep")):
                            refs[ref["path"]] = ref; kinds[ref["path"]] = kind; capture_ids.setdefault(ref["path"], cid)
                    for wrapped in packet["operations"]:
                        refs[wrapped["ref"]["path"]] = wrapped["ref"]; kinds[wrapped["ref"]["path"]] = "operation-status"
                    for stream in packet["streams"]:
                        refs[stream["ref"]["path"]] = stream["ref"]; kinds[stream["ref"]["path"]] = "diagnostic-stream"
                    refs[packet["source_ref"]["path"]] = packet["source_ref"]
                    kinds[packet["source_ref"]["path"]] = "context"
                    rows = []
                    for path, buffers in sorted(packet["objects"].items()):
                        target = self.out / path; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(buffers["stored"])
                        ref = refs[path]
                        rows.append({"object_id": Path(path).stem, "kind": kinds[path], "path": path,
                                     "gzip_bytes": ref["bytes"], "gzip_sha256": ref["sha256"],
                                     "raw_bytes": ref["raw_bytes"], "raw_sha256": ref["raw_sha256"],
                                     "capture_id": capture_ids.get(path)})
                    index = canonical({"schema_version": 1, "objects": rows})
                    (self.out / "index.json").write_bytes(index)
                    result = {"schema_version": 1, "status": "diagnostics-recorded",
                              "profile_ref": file_ref(PROFILE, (self.work / PROFILE).read_bytes()),
                              "source_ref": file_ref("reports/source.json", source_path.read_bytes()),
                              "context_ref": packet["source_ref"],
                              "runtime_ref": file_ref("reports/runtime.json", (reports / "runtime.json").read_bytes()),
                              "index_ref": file_ref("index.json", index), "capture_ids": validated["capture_ids"],
                              "operation_ids": validated["operation_ids"],
                              "stream_ids": [stream["stream_id"] for stream in packet["streams"]],
                              "warning_owners": validated["warning_owners"],
                              "unavailable_capture_ids": validated["unavailable_capture_ids"],
                              "credit": deepcopy(self.profile["credit"])}
                    self.assertEqual(set(result), set(self.profile["capture_result_fields"]))
                    (reports / "metadata.json").write_bytes(canonical(result))
            return guarded(argv, cwd=cwd, env=env)
        return Mock(side_effect=invoke), calls

    def packet(self, *, source_receipt=None):
        """In-memory hash/lineage fixture. Its BREP bytes are NOT native geometry."""
        profile_ref = file_ref(PROFILE, (ROOT / PROFILE).read_bytes())
        objects = {}
        def obj(raw):
            stored = gzip.compress(raw, mtime=0)
            path = "objects/" + sha(stored) + ".gz"
            ref = {**file_ref(path, stored), "raw_bytes": len(raw), "raw_sha256": sha(raw)}
            objects[path] = {"raw": raw, "stored": stored}
            return ref
        if source_receipt is None:
            source_receipt = canonical({"fixture": "SYNTHETIC; no source/runtime/native attestation", "producer": PRODUCER,
                                        "execution": EXECUTION, "run_id": RUN_ID, "job_id": JOB_ID})
        source_ref = obj(source_receipt)
        source_file_ref = {key: source_ref[key] for key in ("path", "bytes", "sha256")}
        scope_path = "configs/mechanical-r2/pv071-observer-qualification-scope.json"
        scope_pin = self.profile["fixed_inputs"][scope_path]
        scope = json.loads((ROOT / scope_path).read_bytes())
        parser = {"path": "runtime/build123d/persistence.py", "bytes": 4610, "sha256": PERSISTENCE_SHA}
        captures, by_id = [], {}
        for slot in self.profile["capture_roster"]:
            cid = slot["id"]; parent = slot.get("parent")
            operation_id = slot.get("operation_id")
            operand = slot.get("source_operand")
            if slot["kind"] == "operation-input":
                operand = slot["operand"]
            recipe = scope["operands"].get(operand, {}).get("recipe_id")
            frame = scope["recipes"].get(recipe, {}).get("frame_id", "IDENTITY")
            parent_record = by_id[parent]["record"] if parent else None
            if parent_record:
                operation_id = parent_record["lineage"]["operation_id"]
                recipe, frame = parent_record["source_recipe"]["recipe_id"], parent_record["source_recipe"]["frame_id"]
            rows = [{"type": "TopAbs_SOLID", "orientation": "TopAbs_FORWARD",
                     "placement": [["0x1.0000000000000p+0", "0x0.0p+0", "0x0.0p+0", "0x0.0p+0"],
                                   ["0x0.0p+0", "0x1.0000000000000p+0", "0x0.0p+0", "0x0.0p+0"],
                                   ["0x0.0p+0", "0x0.0p+0", "0x1.0000000000000p+0", "0x0.0p+0"]],
                     "flags": [False, False, False, True, True, False, True]}]
            empty_seed = cid.startswith("QSEP.result") or (operation_id == "QEMPTY" and slot.get("slot") == "argument")
            if empty_seed:
                rows[0]["type"] = "TopAbs_COMPOUND"
            duplicate = cid.startswith("DUP_UNIT")
            if duplicate:
                compound = deepcopy(rows[0]); compound["type"] = "TopAbs_COMPOUND"
                rows = [compound, rows[0], deepcopy(rows[0])]
            identity_ids = [0, 1, 1] if duplicate else [0]
            parents = []
            if operation_id:
                if slot["kind"] == "operation-result":
                    parents = [operation_id + ".argument.before", operation_id + ".tool.before"]
                elif slot["kind"] == "operation-input":
                    source_id = slot["operand"] if slot["operand"].endswith(".result") else "source." + slot["operand"]
                    parents = [source_id if slot["when"] == "before" else operation_id + "." + slot["slot"] + ".before"]
            if parent:
                parents = [parent]
            if parent or slot["kind"] == "operation-input":
                unchanged = by_id[parents[0]]["record"]["brep_ref"]
                brep = obj(objects[unchanged["path"]]["raw"])
            else:
                brep = obj(("SYNTHETIC-NONNATIVE-BREP:" + cid).encode())
            record = {"schema_version": 1, "capture_id": cid, "kind": slot["kind"],
                      "source_recipe": {"scope_ref": scope_pin, "recipe_id": recipe, "frame_id": frame,
                                        "construction": "duplicate" if duplicate else slot["kind"]},
                      "lineage": {"source_receipt_ref": source_file_ref, "input_capture_ids": parents,
                                  "operation_id": operation_id, "slot": slot.get("slot"), "when": slot.get("when"),
                                  "parent_brep_ref": parent_record["brep_ref"] if parent else None,
                                  "parser_ref": deepcopy(parser) if parent else None},
                      "availability": "available", "unavailable_reason": None, "brep_ref": brep,
                      "topology": {"occurrences": rows, "occurrences_sha256": sha(canonical(rows)),
                                   "identity_class_ids": identity_ids,
                                   "solid_occurrences": sum(row["type"] == "TopAbs_SOLID" for row in rows),
                                   "unique_solids": len({identity for row, identity in zip(rows, identity_ids) if row["type"] == "TopAbs_SOLID"})},
                      "geometry": {"vertices": [], "edges": [], "faces": [], "adjacency": [],
                                   "unsupported": ["SYNTHETIC wire fixture; not a native shape"]},
                      "properties": {"volume_mm3_hex": None if empty_seed else "0x1.0000000000000p+0", "area_mm2_hex": None,
                                     "length_mm_hex": None, "com_mm_hex": None, "inertia_hex": None,
                                     "bounds_mm_hex": None, "bounds_void": True, "errors": ["synthetic values; not native proof"]},
                      "native_validity": True,
                      "readback": {"parent_capture_id": parent, "parent_brep_sha256": parent_record["brep_ref"]["raw_sha256"] if parent else None,
                                   "parser_ref": deepcopy(parser) if parent else None},
                      "observation_errors": [], "credit": deepcopy(self.profile["credit"])}
            wrapped = {"ref": obj(canonical(record)), "record": record}
            captures.append(wrapped); by_id[cid] = wrapped
        streams, operations = [], []
        for op in self.profile["operations"]:
            oid = op["operation_id"]; refs = {}
            for kind in ("errors", "warnings"):
                payload = b"SYNTHETIC owning warning\x00\xff\n" if oid == "QEMPTY" and kind == "warnings" else b""
                frame = b"PV071MDIAG1\n" + bytes([1]) + len(payload).to_bytes(4, "big") + payload
                record = {"stream_id": oid + "." + kind, "operation_id": oid, "kind": kind, "state": "complete",
                          "payload_bytes": len(payload), "payload_sha256": sha(payload), "ref": obj(frame),
                          "dump_return_is_none": True, "dump_error": None}
                streams.append(record); refs[kind] = record["ref"]
            record = {"schema_version": 1, "operation_id": oid, "operation": op["operation"],
                      "ordered_input_ids": op["ordered_operands"],
                      "configuration": {"algorithm": "BOPAlgo_BOP", "list_binding": "OCP.collections.List_TopoDS_Shape",
                                        "operation_enum": "BOPAlgo_" + op["operation"], "non_destructive": True, "run_parallel": False},
                      "perform": {"called": True, "returned_none": True, "exception": None},
                      "has_errors": False, "has_warnings": oid == "QEMPTY", "report_type": "OCP.OCP.Message.Message_Report",
                      "error_stream": refs["errors"], "warning_stream": refs["warnings"],
                      "input_before": [oid + ".argument.before", oid + ".tool.before"],
                      "input_after": [oid + ".argument.after", oid + ".tool.after"],
                      "result_capture": oid + ".result", "readback_capture": oid + ".result.readback",
                      "mutation": {"changed": False, "reason": None}, "dependency_state": "available",
                      "completion": "flagged" if oid == "QEMPTY" else "clean", "credit": deepcopy(self.profile["credit"])}
            operations.append({"ref": obj(canonical(record)), "record": record})
            # These are the exact observed SYNTHETIC stream facts, retained in
            # an existing charged result-metadata slot, not a new unbudgeted blob.
            result_wrapper = by_id[oid + ".result"]
            result_record = result_wrapper["record"]
            old_metadata_path = result_wrapper["ref"]["path"]
            result_record["source_recipe"]["construction"] = {
                "method": "synthetic-owning-Shape-fixture", "shape_access_reason": None,
                "shape_access": {"called": True, "returned_none": False, "exception": None},
                "stream_records": deepcopy(streams[-2:])}
            objects.pop(old_metadata_path)
            result_wrapper["ref"] = obj(canonical(result_record))
        return {"schema_version": 1, "profile_ref": profile_ref, "source_ref": source_ref, "captures": captures,
                "operations": operations, "streams": streams, "objects": objects, "credit": deepcopy(self.profile["credit"])}

    def rebind_record(self, packet, wrapped):
        old = wrapped["ref"]["path"]
        raw = canonical(wrapped["record"]); stored = gzip.compress(raw, mtime=0)
        path = "objects/" + sha(stored) + ".gz"
        wrapped["ref"] = {**file_ref(path, stored), "raw_bytes": len(raw), "raw_sha256": sha(raw)}
        packet["objects"].pop(old)
        packet["objects"][path] = {"raw": raw, "stored": stored}

    def test_profile_is_created_push_with_one_workflow_delta(self):
        result = self.validate_source()
        self.assertEqual((result["producer"], result["execution"], result["provider_job_id"]), (PRODUCER, EXECUTION, JOB_ID))
        self.assertEqual(result["credit"], self.profile["credit"])
        expanded = deepcopy(self.context)
        run = json.loads(expanded["provider_run_body"])
        run.update(url=f"https://api.github.com/repos/{REPOSITORY}/actions/runs/{RUN_ID}", created_at="2026-12-08T12:00:00Z")
        run["repository"]["id"] = 1478831484
        jobs = json.loads(expanded["provider_jobs_body"])
        jobs["provider_extra"] = {"observation": "benign fixture metadata"}
        jobs["jobs"][0].update(steps=[{"number": 1, "name": "Run finite metadata", "status": "in_progress", "conclusion": None}],
                                check_run_url=f"https://api.github.com/repos/{REPOSITORY}/check-runs/123456")
        expanded["provider_run_body"] = canonical(run); expanded["provider_jobs_body"] = canonical(jobs)
        self.assertEqual(self.validate_source(expanded)["provider_job_id"], JOB_ID)
        variants = []
        for key, value in (("unexpected_context_authority", True), ("repository", "unreviewed/repo"), ("run_attempt", "2"), ("event_name", "workflow_dispatch"),
                           ("tracked_clean", False), ("ref", "refs/heads/main"), ("parents", ["e" * 40]),
                           ("message", "reuse old marker"), ("workflow_sha256", "0" * 64),
                           ("changes", ["M\t" + WORKFLOW, "M\tunreviewed.py"])):
            changed = deepcopy(self.context); changed[key] = value; variants.append(changed)
        for field in ("created", "forced", "after"):
            changed = deepcopy(self.context); changed["event"][field] = {"created": False, "forced": True, "after": "e" * 40}[field]
            variants.append(changed)
        for mutation in ("wrong-job", "duplicate", "wrong-run", "wrong-runner", "bool-id", "missing-field", "other-head"):
            changed = deepcopy(self.context); body = json.loads(changed["provider_jobs_body"])
            job = body["jobs"][0]
            if mutation == "wrong-job": job["name"] = "native-method"
            elif mutation == "duplicate": body["jobs"].append(deepcopy(job)); body["total_count"] = 2
            elif mutation == "wrong-run": job["run_id"] += 1
            elif mutation == "wrong-runner": job["runner_name"] = "different-runner"
            elif mutation == "bool-id": job["id"] = True
            elif mutation == "missing-field": job.pop("run_attempt")
            else: job["head_sha"] = "e" * 40
            changed["provider_jobs_body"] = canonical(body); variants.append(changed)
        for i, changed in enumerate(variants):
            with self.subTest(variant=i), self.assertRaises(ValueError): self.validate_source(changed)
        invalid = deepcopy(self.context); invalid["tracked_clean"] = False
        never = Mock(side_effect=AssertionError("invalid source must not reach admission/install"))
        with patch.object(self.subject, "_metadata_context", return_value=(invalid, self.producer_files)):
            rejected = self.subject.run_metadata_profile(self.work, self.work / "invalid-entry", self.env, invoke=never)
        self.assertEqual(rejected["status"], "rejected"); never.assert_not_called()
        self.assertEqual(set(rejected), set(self.profile["run_result_fields"]))
        self.assertEqual(rejected["credit"], self.profile["credit"])
        for path in (self.profile["policy_path"], "configs/mechanical-r2/cad-requirements-lock.txt"):
            drifted = dict(self.producer_files); drifted[path] = "0" * 64
            with self.subTest(path=path), self.assertRaises(ValueError): self.validate_source(pins=drifted)
        for raw in (b'{"total_count":1,"total_count":1,"jobs":[]}', b"x" * 65537):
            changed = deepcopy(self.context); changed["provider_jobs_body"] = raw
            with self.assertRaises(ValueError): self.validate_source(changed)

    def test_legacy_qualification_contract_is_not_impersonated(self):
        self.validate_source()  # The metadata profile accepts its otherwise valid structural fixture.
        legacy = load_subject("tools/pv071_native_ci.py", "pv071_metadata_legacy_isolation_subject")
        with self.assertRaises(ValueError): legacy._source(self.work, self.context)
        changed = deepcopy(self.context)
        changed["ref"] = "refs/heads/ci/pv071-native-" + PRODUCER
        changed["message"] = "Qualify PV071 native software " + PRODUCER
        changed["event"]["head_commit"]["message"] = changed["message"]
        with self.assertRaises(ValueError): self.validate_source(changed)
        template = (ROOT / TEMPLATE).read_text()
        self.assertIn("branches: ['ci/pv071-metadata-*']", template)
        self.assertIn("timeout-minutes: 30", template)
        self.assertNotIn("workflow_dispatch", template)
        self.assertNotIn("setup-python", template)
        self.assertNotIn("pv071_native_ci.py orchestrate", template)
        self.assertNotIn("--state-root", template)
        self.assertEqual(file_ref(TEMPLATE, (ROOT / TEMPLATE).read_bytes()), self.profile["workflow_template"])

    def test_each_phase_requires_fresh_default_shared_admission(self):
        invoke, calls = self.phase_fixture(denied=True)
        command = [sys.executable, "-B", str(self.work / CONTROLLER), "install"]
        result = self.subject._metadata_phase(self.work, self.out, self.env, "metadata-install", command, invoke=invoke)
        self.assertEqual(result["status"], "denied")
        self.assertEqual([a[3] for a in calls], ["check"])
        self.assertFalse((self.out / "toolchain").exists())
        denied_invoke, denied_calls = self.phase_fixture(denied=True)
        with patch.object(self.subject, "_metadata_context", return_value=(self.context, self.producer_files)):
            denied_entry = self.subject.run_metadata_profile(self.work, self.work / "denied-entry", self.env, invoke=denied_invoke)
        self.assertEqual(denied_entry["status"], "denied")
        self.assertEqual([a[3] for a in denied_calls], ["check"])
        self.assertEqual(set(denied_entry), set(self.profile["run_result_fields"]))
        manifest = denied_entry["manifest_ref"]
        manifest_bytes = (self.work / "denied-entry" / manifest["path"]).read_bytes()
        self.assertEqual(file_ref(manifest["path"], manifest_bytes), manifest)
        self.assertLessEqual(len(manifest_bytes), 8192)
        self.assertEqual(denied_entry["credit"], self.profile["credit"])
        self.out = self.work / ".tools/positive-phases"
        self.env = {**self.env, "GITHUB_RUN_ID": str(RUN_ID + 10)}
        invoke, calls = self.phase_fixture()
        for phase, mode in (("metadata-install", "install"), ("metadata-capture", "capture")):
            command[-1] = mode
            result = self.subject._metadata_phase(self.work, self.out, self.env, phase, list(command), invoke=invoke)
            self.assertEqual(result["status"], "succeeded")
            self.assertEqual(set(result), set(self.profile["private_api"]["phase_result_fields"]))
            log = result["log_ref"]; self.assertEqual((self.out / log["path"]).read_bytes(), b"synthetic guarded child log\n")
        self.assertEqual([a[3] for a in calls], ["check", "run", "check", "run"])
        for argv in calls:
            self.assertNotIn("--state-root", argv)
            self.assertEqual(argv[argv.index("--policy") + 1], str(self.work / self.profile["policy_path"]))
        # The public entry must also route an eligible synthetic run through both phases.
        for offset, mode in enumerate(("accepted", "wrong-runtime", "over-baseline"), start=100):
            with self.subTest(public_path=mode):
                self.out = self.work / ("public-" + mode)
                env = {**self.env, "GITHUB_RUN_ID": str(RUN_ID + offset),
                       "LD_LIBRARY_PATH": str(self.work / "existing-host-library-search")}
                context, producer_files = self.source_context(run_id=RUN_ID + offset, job_id=JOB_ID + offset)
                invoke, public_calls = self.orchestration_fixture(wrong_runtime=mode == "wrong-runtime",
                                                                over_baseline=mode == "over-baseline")
                with patch.object(self.subject, "_metadata_context", return_value=(context, producer_files)):
                    entry = self.subject.run_metadata_profile(self.work, self.out, env, invoke=invoke)
                actions = [argv[3] for argv in public_calls]
                if mode == "accepted":
                    self.assertEqual(entry["status"], "diagnostics-recorded")
                    self.assertEqual(actions, ["check", "run", "check", "run"])
                    jobs = [argv[argv.index("--job-id") + 1] for argv in public_calls if argv[3] == "run"]
                    self.assertEqual(jobs, [f"pv071-native-ci-{RUN_ID + offset}-metadata-install",
                                            f"pv071-native-ci-{RUN_ID + offset}-metadata-capture"])
                    capture = json.loads((self.out / "reports/metadata.json").read_bytes())
                    self.assertEqual(len(capture["capture_ids"]), 66)
                    self.assertEqual(capture["runtime_ref"], file_ref("reports/runtime.json", (self.out / "reports/runtime.json").read_bytes()))
                    self.assertEqual(capture["credit"], self.profile["credit"])
                    context_raw = gzip.decompress((self.out / capture["context_ref"]["path"]).read_bytes())
                    self.assertEqual(context_raw, (self.out / capture["source_ref"]["path"]).read_bytes())
                    emitted_source = json.loads(context_raw)
                    self.assertEqual(emitted_source["provider_run_id"], RUN_ID + offset)
                    self.assertEqual(emitted_source["provider_job_id"], JOB_ID + offset)
                else:
                    self.assertEqual(actions, ["check", "run"])
                    self.assertEqual(entry["status"], "failed" if mode == "wrong-runtime" else "denied")
                    self.assertFalse((self.out / "reports/metadata.json").exists())
                    if mode == "over-baseline":
                        self.assertEqual(entry["reason"], "CONTROL_BASELINE_LIMIT")
                        self.assertEqual((self.out / "reports/retained-install-control.bin").read_bytes(), b"i" * 252929)
                self.assertEqual(set(entry), set(self.profile["run_result_fields"]))
                self.assertEqual(entry["credit"], self.profile["credit"])
        wrong, _ = self.phase_fixture(wrong_workspace=True)
        wrong_env = {**self.env, "GITHUB_RUN_ID": str(RUN_ID + 2)}
        with self.assertRaises(ValueError):
            self.subject._metadata_phase(self.work, self.work / "wrong-workspace", wrong_env, "metadata-capture", command, invoke=wrong)
        # A valid terminal record with an oversized original log is refused BEFORE copying.
        out = self.work / ".tools/oversize-phase"; env = {**self.env, "GITHUB_RUN_ID": str(RUN_ID + 1)}
        invoke, _ = self.phase_fixture(log=b"z" * 16385)
        result = self.subject._metadata_phase(self.work, out, env, "metadata-capture", command, invoke=invoke)
        self.assertEqual(result["status"], "hold"); self.assertEqual(result["reason"], "CHANNEL_OUTPUT_LIMIT")
        self.assertIsNone(result["log_ref"])
        external = Path(result["external_ref"]["path"])
        self.assertEqual(external.read_bytes(), b"z" * 16385)

    def test_budget_accounts_every_slot_and_one_byte_short(self):
        for n, admitted in ((0, True), (252928, True), (252929, False)):
            result = self.subject.forecast_metadata_budget(n)
            self.assertEqual(set(result), {"schema_version", "admitted", "reason", "science_limit_bytes",
                "terminal_reserve_bytes", "existing_control_bytes", "fixed_reserved_bytes", "total_reserved_bytes", "remaining_bytes"})
            self.assertIs(result["admitted"], admitted)
            self.assertEqual(result["fixed_reserved_bytes"], 8135680)
            self.assertEqual(result["total_reserved_bytes"], n + 8135680)
            self.assertEqual(result["remaining_bytes"], 8388608 - n - 8135680)
            self.assertEqual(result["reason"], None if admitted else "CONTROL_BASELINE_LIMIT")
        for n in (-1, True, 1.5, "0", None):
            with self.subTest(value=n), self.assertRaises(ValueError): self.subject.forecast_metadata_budget(n)
        self.assertEqual(sum(x["charged_bytes"] for x in self.profile["budget"]["parts"]), 8135680)
        self.assertEqual(self.profile["install_accounting"]["total_initial_install_reservation_bytes"], 4849664)
        writer = self.subject._MetadataWriter(self.work / "small-writer", profile=self.profile, science_limit_bytes=131082)
        self.assertFalse(writer.reserve_installation()["admitted"])
        self.assertEqual(writer.audit()["owned_bytes"], 0)
        writer.prepare("reports/first.bin", b"12345678", category="install-control"); writer.commit()
        before = writer.audit()
        with self.assertRaises(ValueError): writer.prepare("reports/too-big.bin", b"abc", category="install-control")
        self.assertEqual(writer.audit()["owned_bytes"], before["owned_bytes"])
        self.assertFalse((self.work / "small-writer/reports/too-big.bin.candidate").exists())
        with self.assertRaises(ValueError): self.subject._MetadataWriter(self.work / "raised", profile=self.profile, science_limit_bytes=8388609)
        sized = self.subject._MetadataWriter(self.work / "sized-writer", profile=self.profile)
        for category, maximum in (("metadata", 65536), ("brep", 32768)):
            stored = gzip.compress(b"x" * (maximum + 1), mtime=0)
            relative = "objects/" + sha(stored) + ".gz"
            with self.subTest(category=category), self.assertRaises(ValueError):
                sized.prepare(relative, stored, category=category)
            self.assertEqual(sized.audit()["owned_bytes"], 0)
            self.assertFalse((self.work / "sized-writer" / (relative + ".candidate")).exists())
        # Exact pinned installer receipt can be reserved without permitting an unbounded direct write.
        writer = self.subject._MetadataWriter(self.work / "installer-receipt", profile=self.profile)
        self.assertTrue(writer.reserve_installation()["admitted"])
        source = deepcopy(self.profile["private_runtime_source"]); source.pop("prefix_relative")
        prefix = self.work / "installer-receipt/toolchain/Python/3.11.15/x64"
        source.update(expected_prefix=str(prefix), library_directory=str(prefix / "lib"))
        expected = (json.dumps(source, indent=2, sort_keys=True) + "\n").encode()
        reserved = writer.reserve_external("reports/native-runtime-source.json", expected, category="install-control")
        target = self.work / "installer-receipt/reports/native-runtime-source.json"
        self.assertFalse(target.exists()); self.assertEqual(reserved["bytes"], len(expected))
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(expected)
        self.assertEqual(writer.commit_external()["sha256"], sha(expected))

    def test_runtime_and_recheck_enforce_exact_pins(self):
        record = self.runtime_record()
        self.assertIsNone(self.subject._runtime(self.work, self.out, record))
        self.assertEqual(len(record["pins"]), 58)
        variants = []
        for key, value in (("python", "3.12.3"), ("machine", "arm64"), ("lock_sha256", "0" * 64)):
            changed = deepcopy(record); changed[key] = value; variants.append(changed)
        changed = deepcopy(record); changed["pins"]["build123d"] = "0.12.0"; variants.append(changed)
        changed = deepcopy(record); changed["pins"].pop("build123d"); variants.append(changed)
        changed = deepcopy(record); changed["threads"]["OMP_NUM_THREADS"] = "2"; variants.append(changed)
        changed = deepcopy(record); changed["runtime_identity"]["mapped_libpython"] = "/unreviewed/libpython.so"; variants.append(changed)
        changed = deepcopy(record); changed["runtime_identity"]["prefix"] = "/usr"; variants.append(changed)
        for i, changed in enumerate(variants):
            with self.subTest(variant=i), self.assertRaises(ValueError): self.subject._runtime(self.work, self.out, changed)
        self.assertEqual(self.profile["runtime_python_sources"]["build123d.persistence"]["sha256"], PERSISTENCE_SHA)
        self.assertEqual(self.profile["runtime"]["child_limit_seconds"], 240)
        self.assertEqual(self.profile["policy"]["timeout_seconds"], 720)
        self.assertEqual(self.profile["policy"]["memory_limit_mib"], 4096)

    def test_roster_lineage_and_duplicate_occurrence_capture(self):
        packet = self.packet()
        result = self.reader._validate_metadata_packet(packet, self.profile)
        self.assertIs(result["schema_valid"], True)
        self.assertEqual(set(result), set(self.profile["packet_result_fields"]))
        self.assertEqual(result["capture_ids"], [x["id"] for x in self.profile["capture_roster"]])
        self.assertEqual(len(result["capture_ids"]), 66)
        self.assertEqual(result["credit"], self.profile["credit"])
        dup = next(x for x in packet["captures"] if x["record"]["capture_id"] == "DUP_UNIT")
        self.assertEqual((dup["record"]["topology"]["solid_occurrences"], dup["record"]["topology"]["unique_solids"]), (2, 1))
        self.assertEqual([row["type"] for row in dup["record"]["topology"]["occurrences"]],
                         ["TopAbs_COMPOUND", "TopAbs_SOLID", "TopAbs_SOLID"])
        self.assertEqual(dup["record"]["topology"]["identity_class_ids"], [0, 1, 1])
        for mutation in ("missing", "duplicate", "wrong-parent", "collapsed-occurrence", "parser-drift", "stored-corruption", "rehashed-raw-drift", "extra-field"):
            changed = deepcopy(packet)
            if mutation == "missing": changed["captures"].pop()
            elif mutation == "duplicate": changed["captures"][-1] = deepcopy(changed["captures"][0])
            elif mutation in ("wrong-parent", "parser-drift"):
                wrapped = next(x for x in changed["captures"] if x["record"]["capture_id"] == "source.A.readback")
                if mutation == "wrong-parent": wrapped["record"]["readback"]["parent_capture_id"] = "source.BIG"
                else: wrapped["record"]["lineage"]["parser_ref"]["sha256"] = "0" * 64
                self.rebind_record(changed, wrapped)
            elif mutation == "collapsed-occurrence":
                wrapped = next(x for x in changed["captures"] if x["record"]["capture_id"] == "DUP_UNIT")
                wrapped["record"]["topology"]["solid_occurrences"] = 1; self.rebind_record(changed, wrapped)
            elif mutation == "rehashed-raw-drift":
                wrapped = next(x for x in changed["captures"] if x["record"]["capture_id"] == "QPOS.argument.after")
                old_ref = wrapped["record"]["brep_ref"]
                raw = changed["objects"][old_ref["path"]]["raw"] + b":actual-byte-drift"
                stored = gzip.compress(raw, mtime=0); path = "objects/" + sha(stored) + ".gz"
                changed["objects"][path] = {"raw": raw, "stored": stored}
                wrapped["record"]["brep_ref"] = {**file_ref(path, stored), "raw_bytes": len(raw), "raw_sha256": sha(raw)}
                self.rebind_record(changed, wrapped)
                self.assertFalse(next(x for x in changed["operations"] if x["record"]["operation_id"] == "QPOS")["record"]["mutation"]["changed"])
            elif mutation == "stored-corruption":
                path = changed["captures"][0]["ref"]["path"]; changed["objects"][path]["stored"] += b"drift"
            else: changed["unexpected_attestation"] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): self.reader._validate_metadata_packet(changed, self.profile)

    def test_owned_status_full_streams_and_flagged_result_are_distinct(self):
        packet = self.packet(); result = self.reader._validate_metadata_packet(packet, self.profile)
        self.assertEqual(result["operation_ids"], [x["operation_id"] for x in self.profile["operations"]])
        self.assertEqual(result["warning_owners"], ["QEMPTY"])
        warning = next(x for x in packet["streams"] if x["stream_id"] == "QEMPTY.warnings")
        raw = packet["objects"][warning["ref"]["path"]]["raw"]
        self.assertTrue(raw.endswith(b"SYNTHETIC owning warning\x00\xff\n"))
        self.assertEqual(warning["payload_sha256"], sha(raw[17:]))
        self.assertEqual(len(packet["streams"]), 12)
        for mutation in ("other-owner", "missing-stream", "invented-false", "fake-done", "changed-input", "unknown-status"):
            changed = deepcopy(packet)
            wrapped = next(x for x in changed["operations"] if x["record"]["operation_id"] == "QEMPTY")
            if mutation == "other-owner": wrapped["record"]["warning_stream"] = changed["operations"][0]["record"]["warning_stream"]
            elif mutation == "missing-stream": changed["streams"].pop()
            elif mutation == "invented-false": wrapped["record"]["has_errors"] = 0
            elif mutation == "fake-done": wrapped["record"]["perform"]["is_done"] = True
            elif mutation == "changed-input": wrapped["record"]["input_after"] = ["QCUTF.argument.after", "QEMPTY.tool.after"]
            else: wrapped["record"]["completion"] = "clean"  # The actual recorded warning is still true.
            if mutation != "missing-stream": self.rebind_record(changed, wrapped)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): self.reader._validate_metadata_packet(changed, self.profile)
        # An unavailable native result is explicit; it never becomes an empty BREP/zero measure.
        changed = deepcopy(packet)
        wrapped = next(x for x in changed["captures"] if x["record"]["capture_id"] == "QEMPTY.result")
        unused_brep_path = wrapped["record"]["brep_ref"]["path"]
        wrapped["record"].update(availability="unavailable", unavailable_reason="synthetic actual Shape() exception",
                                 brep_ref=None, topology=None, geometry=None, properties=None, native_validity=None)
        construction = wrapped["record"]["source_recipe"]["construction"]
        construction["shape_access_reason"] = "synthetic actual Shape() exception"
        construction["shape_access"] = {"called": True, "returned_none": None,
            "exception": {"stage": "Shape", "type": "RuntimeError", "message": "synthetic actual Shape() exception"}}
        self.rebind_record(changed, wrapped)
        readback = next(x for x in changed["captures"] if x["record"]["capture_id"] == "QEMPTY.result.readback")
        readback["record"].update(availability="unavailable", unavailable_reason="parent Shape unavailable",
                                  brep_ref=None, topology=None, geometry=None, properties=None, native_validity=None)
        readback["record"]["lineage"]["parent_brep_ref"] = None
        readback["record"]["readback"]["parent_brep_sha256"] = None
        self.rebind_record(changed, readback)
        if not any(x["record"]["brep_ref"] and x["record"]["brep_ref"]["path"] == unused_brep_path for x in changed["captures"]):
            changed["objects"].pop(unused_brep_path)
        result = self.reader._validate_metadata_packet(changed, self.profile)
        self.assertIn("QEMPTY.result", result["unavailable_capture_ids"])
        self.assertEqual(result["credit"], self.profile["credit"])

    def test_bounds_and_atomic_failure_preserve_partial_evidence(self):
        out = self.work / "writer"; writer = self.subject._MetadataWriter(out, profile=self.profile)
        first = b"valuable previous evidence\n"
        writer.prepare("reports/prior.bin", first, category="install-control"); writer.commit()
        writer.prepare("reports/pending.bin", b"original candidate", category="install-control")
        with self.assertRaises(RuntimeError): writer.prepare("reports/second.bin", b"bad", category="install-control")
        candidate = out / "reports/pending.bin.candidate"
        self.assertEqual(candidate.read_bytes(), b"original candidate")
        candidate.write_bytes(b"tampered candidate")
        with self.assertRaises(OSError): writer.commit()
        self.assertEqual(writer.audit()["state"], "POISONED")
        self.assertEqual((out / "reports/prior.bin").read_bytes(), first)
        self.assertEqual(candidate.read_bytes(), b"tampered candidate")
        with self.assertRaises(RuntimeError): writer.prepare("reports/retry.bin", b"no retry", category="install-control")
        terminal = writer.write_terminal(b'{"status":"failed","reason":"WRITER_FAILED"}\n')
        self.assertEqual((out / terminal["path"]).read_bytes(), b'{"status":"failed","reason":"WRITER_FAILED"}\n')
        self.assertLessEqual(writer.audit()["owned_bytes"], 8388608)
        # A source receipt mismatch remains preserved and poisons its writer, with no fake commit.
        out2 = self.work / "external-writer"; other = self.subject._MetadataWriter(out2, profile=self.profile)
        other.reserve_external("reports/native-runtime-source.json", b"expected\n", category="install-control")
        target = out2 / "reports/native-runtime-source.json"; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(b"partial")
        with self.assertRaises(OSError): other.commit_external()
        self.assertEqual(target.read_bytes(), b"partial"); self.assertEqual(other.audit()["state"], "POISONED")
        with patch.object(self.subject.os, "fsync", side_effect=OSError("synthetic terminal fsync failure")):
            with self.assertRaises(OSError): other.write_terminal(b"failure\n")

    def test_supervisor_observes_completion_by_deadline_and_reaps(self):
        def process():
            child = Mock(); child.pid = 12345; child.returncode = 0
            child.stdout = Mock(wraps=io.BytesIO(b"synthetic native-child output\n"))
            child.stdout.fileno.return_value = 123456; child.stderr = None
            child.poll.return_value = 0; child.wait.return_value = 0
            return child
        for when, expected in ((239.5, "completed"), (240.1, "timed_out")):
            child = process(); out = self.work / ("supervisor-" + str(when))
            command = [str(out / "toolchain/venv/bin/python"), "-B", str(self.work / READER), "capture", "--out", str(out)]
            clock = Mock(side_effect=[0.0, when] + [when] * 100)
            with patch.object(self.subject.subprocess, "Popen", return_value=child) as spawn, \
                 patch.object(self.subject.time, "monotonic", clock), \
                 patch.object(self.subject.os, "killpg"), \
                 patch.object(self.subject.os, "set_blocking"), \
                 patch.object(self.subject.os, "read", side_effect=lambda fd, n: child.stdout.read(n)), \
                 patch.object(self.subject.selectors, "DefaultSelector", SyntheticSelector):
                report = self.subject._supervise_metadata(self.work, out, self.env, command=command)
            self.assertEqual(report["status"], expected)
            self.assertEqual(set(report), set(self.profile["nested_fields"]["supervisor"]))
            self.assertEqual(report["child_timeout_seconds"], 240)
            self.assertIs(report["reaped"], True); self.assertIs(report["stdout_eof"], True)
            self.assertEqual(spawn.call_count, 1); self.assertTrue(child.wait.called)
            raw = (out / report["log_ref"]["path"]).read_bytes()
            self.assertEqual(raw, b"synthetic native-child output\n")
            self.assertEqual(report["log_ref"]["sha256"], sha(raw))
            if expected == "timed_out": self.assertGreater(report["completion_observed_seconds"], 240)
        # Output overflow is a bounded, truthful partial prefix, never full success or retry.
        overflow_out = self.work / "spool-overflow"
        command = [str(overflow_out / "toolchain/venv/bin/python"), "-B", str(self.work / READER), "capture", "--out", str(overflow_out)]
        child = process(); child.stdout = Mock(wraps=io.BytesIO(b"x" * 49153))
        child.stdout.fileno.return_value = 123456
        with patch.object(self.subject.subprocess, "Popen", return_value=child), \
             patch.object(self.subject.time, "monotonic", side_effect=[0.0] + [1.0] * 100), \
             patch.object(self.subject.os, "killpg"), \
             patch.object(self.subject.os, "set_blocking"), \
             patch.object(self.subject.os, "read", side_effect=lambda fd, n: child.stdout.read(n)), \
             patch.object(self.subject.selectors, "DefaultSelector", SyntheticSelector):
            report = self.subject._supervise_metadata(self.work, overflow_out, self.env, command=command)
        self.assertEqual(report["status"], "output_limit"); self.assertIs(report["output_complete"], False)
        self.assertLessEqual(report["log_ref"]["bytes"], 49152)
        self.assertIs(report["reaped"], True)

    def test_artifact_manifest_separates_provider_retention_and_durability(self):
        index = file_ref("index.json", b"synthetic index\n")
        artifact = {"artifact_id": 999001, "artifact_bytes": 7000000, "artifact_sha256": "1" * 64,
                    "run_id": RUN_ID, "job_id": JOB_ID, "producer": PRODUCER, "execution": EXECUTION,
                    "index_ref": index, "retention_days": 14}
        terminal = {"artifact_id": 999002, "artifact_bytes": 262144, "artifact_sha256": "2" * 64,
                    "run_id": RUN_ID, "job_id": JOB_ID, "producer": PRODUCER, "execution": EXECUTION,
                    "index_ref": index, "retention_days": 14}
        report = self.subject._metadata_transport(artifact, terminal)
        self.assertEqual(set(report), set(self.profile["nested_fields"]["transport_output"]))
        self.assertEqual(report["state"], "provider-only"); self.assertIs(report["promotion_verified"], False)
        self.assertIs(report["local_download_allowed"], True)
        self.assertEqual(report["credit"], self.profile["credit"])
        over = deepcopy(terminal); over["artifact_bytes"] += 1
        self.assertIs(self.subject._metadata_transport(artifact, over)["local_download_allowed"], False)
        changed = deepcopy(terminal); changed["job_id"] += 1
        with self.assertRaises(ValueError): self.subject._metadata_transport(artifact, changed)
        with self.assertRaises(ValueError): self.subject._metadata_transport(artifact, terminal, promoted={"verified": True})
        packet = self.packet(); packet["credit"]["target_case_credit"] = True
        with self.assertRaises(ValueError): self.reader._validate_metadata_packet(packet, self.profile)
        self.assertFalse(any(self.profile["credit"].values()))


if __name__ == "__main__":
    unittest.main()
