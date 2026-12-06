"""Pure admission-orchestration tests for bounded hosted dispatch."""
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import urllib.error
from unittest.mock import Mock, patch

SPEC = importlib.util.spec_from_file_location(
    "hosted_dispatch", Path(__file__).resolve().parents[1] /
    "tools/dispatch-mechanical-r2/hosted_dispatch.py")
dispatch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dispatch)


class HostedDispatch(unittest.TestCase):
    def setUp(self):
        self.mode = "capture056-attempt03"
        self.head, self.parent = "1" * 40, "2" * 40
        self.event = dict(created=True, deleted=False, after=self.head,
                          head_commit={"message": dispatch.marker_subject(self.mode)})
        self.env = dict(GITHUB_RUN_ATTEMPT="1", GITHUB_EVENT_NAME="push",
                        GITHUB_REPOSITORY=dispatch.REPOSITORY, RUNNER_ENVIRONMENT="github-hosted",
                        GITHUB_REF=f"refs/heads/dispatch/mechanical-r2/{self.mode}", GITHUB_SHA=self.head)

    def test_only_first_creation_push_matches(self):
        self.assertEqual(dispatch.request_mode(self.env, self.event), self.mode)
        for env, event in (
                ({**self.env, "GITHUB_RUN_ATTEMPT": "2"}, self.event),
                ({**self.env, "GITHUB_REF": "refs/heads/main"}, self.event),
                (self.env, {**self.event, "created": False}),
                (self.env, {**self.event, "head_commit": {"message": "Unreviewed change"}}),
                ({**self.env, "RUNNER_ENVIRONMENT": "self-hosted"}, self.event)):
            with self.subTest(env=env, event=event), self.assertRaises(ValueError):
                dispatch.request_mode(env, event)

    def test_manual_dispatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "newly created exact push"):
            dispatch.request_mode({**self.env, "GITHUB_EVENT_NAME": "workflow_dispatch"}, self.event)

    def test_history_paginates_and_rejects_an_earlier_canceled_run(self):
        branch = self.env["GITHUB_REF"].removeprefix("refs/heads/")
        first = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        earlier = {**first, "id": 10, "head_sha": self.parent, "conclusion": "cancelled"}
        payloads = [io.BytesIO(json.dumps({"total_count": 2, "workflow_runs": [record]}).encode())
                    for record in (first, earlier)]
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(dispatch, "HISTORY_PAGE_SIZE", 1),
              patch.object(dispatch.urllib.request, "urlopen", side_effect=payloads) as api):
            summary = Path(directory)
            with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                dispatch.read_run_history(branch, self.head, 20, summary)
            calls = [call.args[0] for call in api.call_args_list]
            self.assertEqual(len(calls), 2)
            self.assertTrue(all(request.get_method() == "GET" and
                                request.get_header("Authorization") is None for request in calls))
            self.assertIn("page=2", calls[1].full_url)
            receipt = json.loads((summary / "workflow-history.json").read_text())
            self.assertEqual(receipt["observed_run_ids"], [20, 10])
            self.assertEqual(receipt["status"], "denied")
            self.assertIn("earlier push run", receipt["reason"])
            self.assertEqual(len(receipt["pages"][0]["sha256"]), 64)

    def test_history_requires_current_sha_and_redacts_transport_failure(self):
        branch = self.env["GITHUB_REF"].removeprefix("refs/heads/")
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        cases = [
            ({"total_count": 1, "workflow_runs": [current]}, True),
            ({"total_count": 1, "workflow_runs": [{**current, "head_sha": self.parent}]}, False),
            ({"total_count": 0, "workflow_runs": []}, False),
            (urllib.error.HTTPError("https://example.test", 403, "sensitive detail", {}, None), False),
        ]
        for payload, eligible in cases:
            with self.subTest(eligible=eligible, payload=type(payload)), tempfile.TemporaryDirectory() as directory:
                response = (io.BytesIO(json.dumps(payload).encode()) if isinstance(payload, dict) else payload)
                with patch.object(dispatch.urllib.request, "urlopen", side_effect=[response]):
                    summary = Path(directory)
                    if eligible:
                        dispatch.read_run_history(branch, self.head, 20, summary)
                    else:
                        with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                            dispatch.read_run_history(branch, self.head, 20, summary)
                    receipt = (summary / "workflow-history.json").read_text()
                    self.assertNotIn("sensitive detail", receipt)
                    self.assertEqual(json.loads(receipt)["status"] == "accepted-first-push", eligible)

    def test_marker_binds_event_parent_and_request_only(self):
        request = dict(schema_version=1, mode=self.mode, event="push", source_commit=self.parent)
        changes = [f"A\t{dispatch.request_path(self.mode)}"]
        def check(candidate, diff):
            dispatch.validate_marker(self.mode, "push", self.head, self.head, [self.parent],
                                     dispatch.marker_subject(self.mode), diff, candidate)
        check(request, changes)
        for candidate, diff in (
                ({**request, "event": "workflow_dispatch"}, changes),
                ({**request, "source_commit": self.head}, changes),
                ({**request, "schema_version": True}, changes),
                (request, [*changes, "M\ttools/capture_mechanical_r2_system.cjs"])):
            with self.subTest(candidate=candidate, diff=diff), self.assertRaises(ValueError):
                check(candidate, diff)

    def test_probe_hydration_uses_hashed_runtime_and_30_blob_verification(self):
        fixture = json.dumps({"inputs": [{"path": "experiments/fixture.py"},
                                         {"path": "ignore-this-path"}]}).encode()
        verified = {"hashes": {str(i): "digest" for i in range(30)},
                    "eligible_final_verdict": False}

        def run_phase(*args, **options):
            if "--verify-inputs-only" in args:
                options["stdout"].write(json.dumps(verified).encode())

        with (tempfile.TemporaryDirectory() as directory,
              patch.object(dispatch, "PACKET_RUNTIME_SHA256", hashlib.sha256(fixture).hexdigest()),
              patch.object(dispatch, "fetch_blob_paths") as blobs,
              patch.object(dispatch, "run", side_effect=run_phase),
              patch.object(dispatch.subprocess, "check_output", return_value=fixture),
              patch.object(dispatch.subprocess, "run")):
            summary = Path(directory)
            dispatch.hydrate(dispatch.MODES[0], self.head, summary)
            self.assertEqual(blobs.call_count, 2)
            packet, packet_paths = blobs.call_args_list[0].args
            self.assertEqual(packet, dispatch.PACKET)
            self.assertIn(f"{dispatch.PACKET_DIR}/native-properties.json", packet_paths)
            producer, source_paths = blobs.call_args_list[1].args
            self.assertEqual(producer, dispatch.PRODUCER)
            self.assertIn("experiments/fixture.py", source_paths)
            self.assertNotIn("ignore-this-path", source_paths)
            self.assertEqual(json.loads((summary / "input-verification.json").read_text()), verified)

    def test_release_byte_hashes_detect_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            vendor = Path(directory) / "vendor"
            shutil.copytree(dispatch.VENDOR, vendor)
            self.assertEqual(dispatch.verify_vendor(vendor)["release"], "v0.8.0")
            with (vendor / "scripts/job_dispatch.py").open("a") as file:
                file.write("# changed\n")
            with self.assertRaisesRegex(ValueError, "byte hash mismatch"):
                dispatch.verify_vendor(vendor)

    def test_policies_reserve_headroom(self):
        for mode in dispatch.MODES:
            policy = dispatch.check_policy(dispatch.CONFIG / f"{mode}-policy.json")
            self.assertGreater(policy["scratch_limit_mib"], 500)
            self.assertLessEqual(policy["memory_limit_mib"], 4096)
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "policy.json"
            dispatch.json_write(candidate, dict(max_concurrent_jobs=2, min_free_disk_gib=6,
                                                min_available_memory_mib=2048))
            with self.assertRaises(ValueError):
                dispatch.check_policy(candidate)

    def test_native_cache_miss_stops_before_fetch_or_install(self):
        mode = dispatch.MODES[0]
        ref = f"refs/heads/dispatch/mechanical-r2/{mode}"
        request = dict(schema_version=1, mode=mode, event="push", source_commit=self.parent)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / "event.json"
            event.write_text(json.dumps({**self.event,
                "head_commit": {"message": dispatch.marker_subject(mode)}}))
            env = {**self.env, "GITHUB_REF": ref, "DISPATCH_EVIDENCE": str(root / "evidence"),
                   "GITHUB_EVENT_PATH": str(event), "GITHUB_RUN_ID": "20",
                   "RUNNER_TOOL_CACHE": str(root / "empty-cache")}
            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch.platform, "system", return_value="Linux"),
                  patch.object(dispatch.platform, "machine", return_value="x86_64"),
                  patch.object(dispatch, "git", side_effect=[
                      f"{self.head} {self.parent}", json.dumps(request), dispatch.marker_subject(mode),
                      f"A\t{dispatch.request_path(mode)}"]),
                  patch.object(dispatch, "dispatch") as phase,
                  patch.object(dispatch, "read_run_history") as history):
                with self.assertRaisesRegex(RuntimeError, "Required cached Python"):
                    dispatch.main()
                history.assert_called_once()
                phase.assert_not_called()
            result = json.loads((root / "evidence/summary/result-index.json").read_text())
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["files"], [])

    def test_recreated_push_never_reaches_capacity_or_any_expensive_phase(self):
        branch = self.env["GITHUB_REF"].removeprefix("refs/heads/")
        request = dict(schema_version=1, mode=self.mode, event="push", source_commit=self.parent)
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        earlier = {**current, "id": 10, "conclusion": "failure"}
        data = io.BytesIO(json.dumps({"total_count": 2, "workflow_runs": [current, earlier]}).encode())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / "event.json"
            event.write_text(json.dumps(self.event))
            env = {**self.env, "DISPATCH_EVIDENCE": str(root / "evidence"),
                   "GITHUB_EVENT_PATH": str(event), "GITHUB_RUN_ID": "20"}
            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch, "CAPTURE", dispatch.ROOT / "synthetic-not-created"),
                  patch.object(dispatch.platform, "system", return_value="Linux"),
                  patch.object(dispatch.platform, "machine", return_value="x86_64"),
                  patch.object(dispatch, "git", side_effect=[
                      f"{self.head} {self.parent}", json.dumps(request), dispatch.marker_subject(self.mode),
                      f"A\t{dispatch.request_path(self.mode)}", ""]),
                  patch.object(dispatch.urllib.request, "urlopen", return_value=data),
                  patch.object(dispatch, "dispatch") as phase):
                with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                    dispatch.main()
                phase.assert_not_called()
            result = json.loads((root / "evidence/summary/result-index.json").read_text())
            self.assertEqual(result["phase"], "workflow-history")
            self.assertEqual(result["files"], [])

    def test_summary_indexes_only_upload_tree_and_caps_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "stage/interface057-probe01"
            output.mkdir(parents=True)
            summary = root / "summary"
            summary.mkdir()
            (output.parent / "unrelated.txt").write_text("ignore")
            (output / "a.json").write_text("{}")
            (output / "b.json").write_text("{}")
            (output / "c.json").write_text('["large file"]')
            (output / "step.gz").write_bytes(b"retain only in raw artifact")
            with (patch.object(dispatch, "DIAGNOSTIC_FILE_BYTES", 4),
                  patch.object(dispatch, "DIAGNOSTIC_TOTAL_BYTES", 3)):
                dispatch.summarize(output, summary, {}, True)
            index = json.loads((summary / "result-index.json").read_text())
            self.assertEqual([item["path"] for item in index["files"]],
                             ["a.json", "b.json", "c.json", "step.gz"])
            self.assertEqual(index["files"][0]["sha256"], dispatch.sha(output / "a.json"))
            self.assertEqual(index["diagnostics"], {
                "copied_bytes": 2, "omissions": [
                    {"path": "b.json", "reason": "total-limit"},
                    {"path": "c.json", "reason": "file-limit"},
                ]})
            self.assertEqual([path.name for path in (summary / "diagnostics").iterdir()], ["a.json"])

    def test_cleanup_reaps_server(self):
        server = Mock()
        server.poll.return_value = None
        dispatch.stop_server(server)
        server.terminate.assert_called_once()
        server.wait.assert_called_once_with(timeout=5)
        server.kill.assert_not_called()

    @unittest.skipUnless(shutil.which("node"), "Synthetic process-group test requires Node")
    def test_owned_browser_preload_keeps_child_in_group_and_force_closes(self):
        node = subprocess.check_output(["node", "-p", "process.execPath"], text=True).strip()
        script = """
const assert = require('node:assert/strict');
const {spawn, execFileSync} = require('node:child_process');
const pgid = pid => execFileSync('ps', ['-o', 'pgid=', '-p', String(pid)], {encoding:'utf8'}).trim();
const child = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], {detached:true});
const other = spawn(process.env.MECHANICAL_R2_NODE_ALIAS, ['-e', 'setInterval(() => {}, 1000)'], {detached:true});
for (const proc of [child, other]) {
  proc.on('exit', (_code, signal) => assert.equal(signal, 'SIGKILL'));
}
try {
  assert.notEqual(pgid(other.pid), pgid(process.pid));
  assert.equal(pgid(child.pid), pgid(process.pid), 'owned child escaped process group');
  assert(process.kill(-child.pid, 'SIGKILL'));
  assert(process.kill(-other.pid, 'SIGKILL'));
} catch (error) {
  child.kill('SIGKILL');
  other.kill('SIGKILL');
  throw error;
}
"""
        with tempfile.TemporaryDirectory() as directory:
            alias = Path(directory) / "node-alias"
            alias.symlink_to(node)
            options = dict(env={**os.environ, "MECHANICAL_R2_OWNED_BROWSER": node,
                                "MECHANICAL_R2_NODE_ALIAS": str(alias)},
                           capture_output=True, text=True, timeout=5)
            baseline = subprocess.run([node, "-e", script], **options)
            self.assertNotEqual(baseline.returncode, 0)
            self.assertIn("owned child escaped process group", baseline.stderr)
            shim = dispatch.HERE / "owned_browser_group.cjs"
            guarded = subprocess.run([node, "--require", str(shim), "-e", script], **options)
            self.assertEqual(guarded.returncode, 0, guarded.stderr)
