"""Pure admission-orchestration tests for bounded hosted dispatch."""
import base64
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import urllib.error
import zipfile
from unittest.mock import Mock, patch

SPEC = importlib.util.spec_from_file_location(
    "hosted_dispatch", Path(__file__).resolve().parents[1] /
    "tools/dispatch-mechanical-r2/hosted_dispatch.py")
dispatch = importlib.util.module_from_spec(SPEC)
with patch.object(sys, "path", [str(Path(SPEC.origin).parent), *sys.path]):
    SPEC.loader.exec_module(dispatch)
CONTROLS_MODE = "native-controls059-attempt01"
CONTROLS_MODULE = "experiments.mechanical_r2_probe_controls"
CONTROLS_INPUTS = (
    "experiments/mechanical_r2_interface_probe.py",
    "experiments/mechanical_r2_probe_controls.py",
    "configs/mechanical-r2/cad-requirements-lock.txt",
)
native = sys.modules["install_native_python"]
chromium = sys.modules["install_chromium"]
STATE_MODE = "native-state060-attempt01"
STATE_MODULE = "experiments.mechanical_r2_operand_state_probe"
STATE_INPUTS = (
    "experiments/mechanical_r2_interface_probe.py",
    "experiments/mechanical_r2_probe_controls.py",
    "experiments/mechanical_r2_operand_state_probe.py",
    "experiments/mechanical_r2_routing_support.py",
    "experiments/mechanical_r2_boolean.py",
    "configs/mechanical-r2/cad-requirements-lock.txt",
)
OWNED_MODE = "native-owned061-attempt01"
OWNED_MODULE = "experiments.mechanical_r2_owned_controls"
OWNED_INPUTS = (*STATE_INPUTS, "experiments/mechanical_r2_owned_controls.py")
SOURCE_MODE = "native-source062-attempt01"
SOURCE_MODULE = "experiments.mechanical_r2_source_probe"
SOURCE_INPUTS = (*OWNED_INPUTS, "experiments/mechanical_r2_source_probe.py")
PAIR_LOCAL_MODE = "native-pair-local063-attempt01"
PAIR_LOCAL_MODULE = "experiments.mechanical_r2_pair_local_probe"
PAIR_LOCAL_INPUTS = (*SOURCE_INPUTS, "experiments/mechanical_r2_pair_local_probe.py")
REPLAY_MODE = "capture-replay058-064-attempt01"
SOURCE_POSITIVE_REPLAY_MODE = "capture-source065-attempt01"
SOURCE_POSITIVE_REPLAY_STAGE = "mechanical-source-positive-065"
SOURCE_POSITIVE_REPLAY_SECOND_MODE = "capture-source065-attempt02"
CORPUS_MODE = "native-interface064-attempt01"
CORPUS_MODULE = "experiments.mechanical_r2_interface_corpus"
CORPUS_INPUTS = (*PAIR_LOCAL_INPUTS, "experiments/mechanical_r2_interface_corpus.py")
SOURCE_POSITIVE_MODE = "native-source-positive065-attempt01"
SOURCE_POSITIVE_MODULE = "experiments.mechanical_r2_source_positive_probe"
SOURCE_POSITIVE_INPUTS = (*CORPUS_INPUTS, "experiments/mechanical_r2_source_positive_probe.py")
ARCHIVED_GLOBAL_DIRECTORY = "research/evidence/mechanical-source-interface-062/attempt01"
ARCHIVED_GLOBAL_HASHES = {
    f"{ARCHIVED_GLOBAL_DIRECTORY}/persistent-jacket.json":
        "d29b61b10abfa3da4301e74529bdfc27db7d4a41a28fe70abd3bd9c15872e1b9",
    f"{ARCHIVED_GLOBAL_DIRECTORY}/manifest.json":
        "0bcb7d06d2cc010ebe91da192c9b6cdebb85eeaf5d99645661f3de1e02cafb6b",
}


PCB8_RELIEF_MODE = "native-pcb8-relief068-attempt01"
CAPTURE_AUTH_MODE = "capture-source065-attempt03"
GNSS_AUTH_MODE = "native-gnss067-attempt01"
PCB8_REPLAY_MODE = "capture-pcb8-relief068-attempt01"
PCB8_TOPOLOGY_MODE = "native-pcb8-topology069-attempt01"
PCB8_LOCAL_TRIM_MODE = "native-pcb8-local-trim070-attempt01"
PCB8_LOCAL_TRIM_REPLAY_MODE = "capture-pcb8-local-trim070-attempt01"
PCB8_LOCAL_TRIM_REPLAY_STAGE = "mechanical-pcb8-local-trim-070"
PCB8_TOPOLOGY_REPLAY_MODE = "capture-pcb8-topology069-attempt01"
PCB8_TOPOLOGY_REPLAY_STAGE = "mechanical-pcb8-topology-069"
PCB8_REPLAY_STAGE = "mechanical-pcb8-relief-068"
GNSS_REPLAY_MODE = "capture-gnss067-attempt01"
GNSS_REPLAY_STAGE = "mechanical-gnss-finish-067"


class HostedDispatch(unittest.TestCase):
    def setUp(self):
        self.mode = dispatch.MODES[1]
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

    def test_new_refs_bind_specific_runner_images_and_old_refs_are_ineligible(self):
        self.assertEqual(dispatch.RUNNER_IMAGES, {"interface057-probe02": "ubuntu-24.04",
                                                 "capture056-attempt06": "ubuntu-22.04",
                                                 CONTROLS_MODE: "ubuntu-24.04",
                                                 STATE_MODE: "ubuntu-24.04",
                                                 OWNED_MODE: "ubuntu-24.04",
                                                 SOURCE_MODE: "ubuntu-24.04",
                                                 PAIR_LOCAL_MODE: "ubuntu-24.04",
                                                 CORPUS_MODE: "ubuntu-24.04",
                                                 REPLAY_MODE: "ubuntu-22.04",
                                                 SOURCE_POSITIVE_MODE: "ubuntu-24.04",
                                                 SOURCE_POSITIVE_REPLAY_MODE: "ubuntu-22.04",
                                                 SOURCE_POSITIVE_REPLAY_SECOND_MODE: "ubuntu-22.04",
                                                 CAPTURE_AUTH_MODE: "ubuntu-22.04",
                                                 GNSS_AUTH_MODE: "ubuntu-24.04",
                                                 GNSS_REPLAY_MODE: "ubuntu-22.04",
                                                 PCB8_RELIEF_MODE: "ubuntu-24.04",
                                                 PCB8_REPLAY_MODE: "ubuntu-22.04",
                                                 PCB8_TOPOLOGY_MODE: "ubuntu-24.04",
                                                 PCB8_TOPOLOGY_REPLAY_MODE: "ubuntu-22.04",
                                                 PCB8_LOCAL_TRIM_MODE: "ubuntu-24.04",
                                                 PCB8_LOCAL_TRIM_REPLAY_MODE: "ubuntu-22.04"})
        workflow = (dispatch.ROOT / ".github/workflows/mechanical-r2-dispatch.yml").read_text()
        prefix = "refs/heads/dispatch/mechanical-r2/"
        self.assertIn(
            f"(github.ref == '{prefix}capture056-attempt06' || github.ref == '{prefix}{REPLAY_MODE}')"
            " && 'ubuntu-22.04' || 'ubuntu-24.04'", workflow)
        self.assertIn("configs/dispatch/capture056-attempt06-request.json", workflow)
        self.assertIn(dispatch.marker_subject("capture056-attempt06"), workflow)
        self.assertIn("research/evidence/mechanical-checkpointed-system-056/capture-06/", workflow)
        self.assertEqual(dispatch.CAPTURE.relative_to(dispatch.ROOT).as_posix(),
                         "research/evidence/mechanical-checkpointed-system-056/capture-06")
        pin_path = dispatch.CONFIG / "capture056-attempt06-chromium.json"
        policy_path = dispatch.CONFIG / "capture056-attempt06-policy.json"
        self.assertEqual(dispatch.CHROMIUM_PIN, pin_path)
        self.assertTrue(pin_path.is_file())
        self.assertTrue(policy_path.is_file())
        pin = json.loads(pin_path.read_text())
        self.assertEqual(pin["version"], "161.0.8206.0")
        self.assertEqual(pin["generation"], "1796591707931484")
        for attempt in ("04", "05"):
            self.assertNotIn(f"dispatch/mechanical-r2/capture056-attempt{attempt}", workflow)
            self.assertNotIn(f"/capture-{attempt}/", workflow)
            self.assertEqual(pin_path.read_bytes(),
                             (dispatch.CONFIG / f"capture056-attempt{attempt}-chromium.json").read_bytes())
            self.assertEqual(policy_path.read_bytes(),
                             (dispatch.CONFIG / f"capture056-attempt{attempt}-policy.json").read_bytes())
        for old in ("interface057-probe01", "capture056-attempt03", "capture056-attempt04",
                    "capture056-attempt05"):
            with self.assertRaisesRegex(ValueError, "Unexpected mode"):
                dispatch.request_mode({**self.env, "GITHUB_REF": f"refs/heads/dispatch/mechanical-r2/{old}"},
                                      {**self.event, "head_commit": {"message": dispatch.marker_subject(old)}})

    def test_controls_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(CONTROLS_MODE, 2)

    def test_state_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(STATE_MODE, 3)

    def test_owned_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(OWNED_MODE, 4)

    def test_source_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(SOURCE_MODE, 5)

    def test_pair_local_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(PAIR_LOCAL_MODE, 6)

    def test_corpus_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(CORPUS_MODE, 7)

    def test_replay_mode_binds_exact_first_creation_push_and_workflow_selector(self):
        self.assert_mode_first_push_and_selector(REPLAY_MODE, 8)

    def test_source_positive_capture_mode_preserves_routes_and_existing_browser_pins(self):
        mode = SOURCE_POSITIVE_REPLAY_MODE
        self.assertEqual(dispatch.MODES[:10], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
        ))
        self.assertEqual(getattr(dispatch, "SOURCE_POSITIVE_REPLAY_MODE", None), mode)
        self.assert_mode_first_push_and_selector(mode, 10)
        self.assertEqual(dispatch.RUNNER_IMAGES[mode], "ubuntu-22.04")
        self.assertNotIn(mode, dispatch.CURRENT_NATIVE_INPUTS)
        policy = dispatch.CONFIG / f"{mode}-policy.json"
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / "capture056-attempt06-policy.json").read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575")
        self.assertEqual(dispatch.sha(dispatch.CHROMIUM_PIN),
                         "b81a921bf4ccb2ee3a0a91a1833fa80fa51547c05458c0648297a413c696fbb4")

    def test_source_positive_capture_manifest_has_one_replay_and_rejects_scope_drift(self):
        mode = SOURCE_POSITIVE_REPLAY_MODE
        manifest = dispatch.load_replay_manifest(mode)
        self.assertEqual(dispatch.SOURCE_POSITIVE_REPLAY_MANIFEST,
                         dispatch.CONFIG / f"{mode}-manifest.json")
        self.assertEqual(dispatch.load_replay_manifest()["mode"], REPLAY_MODE)
        self.assertEqual(manifest["mode"], mode)
        self.assertEqual(manifest["distinct_paths"], 6)
        self.assertEqual(manifest["mobile_overflow_only"],
                         {"stage_suffix": "065", "width": 390, "height": 844})
        replay, = manifest["replays"]
        self.assertEqual(replay["stage"], SOURCE_POSITIVE_REPLAY_STAGE)
        self.assertEqual(replay["native_run"], 47820536880)
        base = f"research/evidence/{SOURCE_POSITIVE_REPLAY_STAGE}"
        self.assertEqual(replay["expected_rows"], len(json.loads(
            (dispatch.ROOT / base / "visualization/data.json").read_text())["rows"]))
        for field, names in (
            ("viewer_inputs", [f"visualization/{n}" for n in ("replay.html", "data.json", "summary.svg")]),
            ("raw_fetch_inputs", [f"attempt01/{n}" for n in
                                  ("manifest.json", "pcb8-positive-common.brep", "pcb8-positive-query-ready.json")]),
        ):
            self.assertCountEqual([x["path"] for x in replay[field]], [f"{base}/{n}" for n in names])
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "manifest.json"
            for defect in ("stage", "archive", "oversized"):
                with self.subTest(defect=defect):
                    changed = json.loads(json.dumps(manifest))
                    case = changed["replays"][0]
                    raw = case["raw_fetch_inputs"][0]
                    if defect == "stage":
                        case["stage"] = "mechanical-interface-corpus-064"
                    elif defect == "archive":
                        raw["path"] = f"{base}/attempt01/provider-stage.zip"
                    else:
                        raw["bytes"] = 2 * 1024 * 1024 + 1
                    candidate.write_text(json.dumps(changed))
                    with patch.object(dispatch, "SOURCE_POSITIVE_REPLAY_MANIFEST", candidate):
                        with self.assertRaises(ValueError):
                            dispatch.load_replay_manifest(mode)

    def test_source_positive_capture_hydrates_only_current_static_inputs(self):
        mode = SOURCE_POSITIVE_REPLAY_MODE
        manifest = dispatch.load_replay_manifest(mode)
        paths = {name: item["sha256"]
                 for name, item in dispatch.replay_asset_index(manifest).items()}
        manifest_path = f"configs/dispatch/{mode}-manifest.json"
        bootstrap = {path.strip("/") for path in dispatch.BASE_PATHS}
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(dispatch, "fetch_blob_paths") as fetched,
              patch.object(dispatch, "run") as execute,
              patch.object(dispatch.subprocess, "run") as sparse):
            summary = Path(directory)
            dispatch.hydrate(mode, self.head, summary)
            execute.assert_not_called()
            requested = set()
            for call in fetched.call_args_list:
                head, names = call.args
                self.assertEqual(head, self.head)
                self.assertTrue(set(names) <= {*paths, manifest_path, *bootstrap})
                requested.update(names)
            self.assertTrue(set(paths) <= requested)
            sparse.assert_called_once()
            patterns = set(sparse.call_args.kwargs["input"].splitlines())
            self.assertTrue({f"/{name}" for name in paths} <= patterns)
            self.assertTrue(patterns <= {*dispatch.BASE_PATHS, *(f"/{name}" for name in paths),
                                         f"/{manifest_path}"})
            self.assertEqual(json.loads((summary / "input-verification.json").read_text()),
                             dict(mode=mode, head=self.head, hashes=paths, eligible_final_verdict=False))

    def test_source_positive_capture_has_three_guarded_phases_and_owned_execution_alias(self):
        mode = SOURCE_POSITIVE_REPLAY_MODE
        message = dispatch.marker_subject(mode)
        request = dict(schema_version=1, mode=mode, event="push", source_commit=self.parent)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence = root / "evidence"
            summary, tools, output = (evidence / "summary", evidence / "toolchain",
                                      evidence / "stage" / mode)
            event = root / "event.json"
            event.write_text(json.dumps({**self.event, "head_commit": {"message": message}}))
            ref = f"refs/heads/dispatch/mechanical-r2/{mode}"
            env = {**self.env, "GITHUB_REF": ref, "DISPATCH_EVIDENCE": str(evidence),
                   "GITHUB_EVENT_PATH": str(event), "GITHUB_RUN_ID": "20"}
            phases, aliases = [], []

            def guard(policy, phase, command, job_id, actual_summary):
                self.assertEqual(policy.name, f"{mode}-policy.json")
                self.assertEqual(job_id, f"{mode}-20-{phase}")
                self.assertEqual(actual_summary, summary)
                phases.append((phase, command[3:]))
                if phase == "execution":
                    alias = Path(command[-1])
                    self.assertTrue(alias.is_dir())
                    aliases.append(alias)
                    raise RuntimeError("capture stopped")

            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch.platform, "system", return_value="Linux"),
                  patch.object(dispatch.platform, "machine", return_value="x86_64"),
                  patch.object(dispatch.platform, "freedesktop_os_release",
                               return_value={"ID": "ubuntu", "VERSION_ID": "22.04"}),
                  patch.object(dispatch, "git", side_effect=[
                      f"{self.head} {self.parent}", json.dumps(request), message,
                      f"A\t{dispatch.request_path(mode)}"]),
                  patch.object(dispatch, "dispatch", side_effect=guard),
                  patch.object(dispatch, "read_run_history") as history):
                with self.assertRaisesRegex(RuntimeError, "capture stopped"):
                    dispatch.main()
            history.assert_called_once_with(ref.removeprefix("refs/heads/"), self.head, 20, summary)
            alias, = aliases
            self.assertFalse(alias.exists())
            self.assertEqual(phases, [
                ("inputs", ["hydrate", mode, self.head, str(summary)]),
                ("install", ["install", mode, str(tools), str(summary)]),
                ("execution", ["capture-replays", self.head, str(tools), str(summary),
                               str(output), str(alias)]),
            ])

    def test_source_positive_capture_child_selects_065_manifest_and_committed_page(self):
        mode = SOURCE_POSITIVE_REPLAY_MODE
        manifest = dispatch.load_replay_manifest(mode)
        assets = dispatch.replay_asset_index(manifest)
        replay, = manifest["replays"]
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory).resolve()
            summary, tools, output = (evidence / "summary", evidence / "toolchain",
                                      evidence / "stage" / mode)
            for owned in (summary, tools, output.parent):
                owned.mkdir()
            dispatch.json_write(summary / "input-verification.json", dict(
                mode=mode, head=self.head, eligible_final_verdict=False,
                hashes={name: item["sha256"] for name, item in assets.items()}))
            pins = dict(node=dispatch.NODE, playwright=dispatch.PLAYWRIGHT, chromium="161.0.8206.0",
                        node_path="/fixture/node", browser="/fixture/chromium",
                        playwright_core_bundle_sha256=dispatch.PLAYWRIGHT_BUNDLE_SHA256,
                        owned_browser_group_sha256=dispatch.sha(dispatch.HERE / "owned_browser_group.cjs"))
            dispatch.json_write(summary / "toolchain.json", pins)
            server = Mock()
            server.poll.return_value = None
            response = io.BytesIO(b"")
            response.headers = {"X-Source-Commit": self.head}
            opener = Mock()
            opener.open.return_value = response
            origin = f"http://127.0.0.1:{dispatch.PORT}"
            source_path = f"research/evidence/{replay['stage']}/visualization/replay.html"

            def capture(*args, **kwargs):
                self.assertEqual(args, (
                    pins["node_path"], "--require", str(dispatch.HERE / "owned_browser_group.cjs"),
                    str(dispatch.HERE / "replay_capture.cjs"), origin, str(output), pins["browser"],
                    str(dispatch.SOURCE_POSITIVE_REPLAY_MANIFEST), self.head,
                ))
                self.assertEqual(kwargs["env"], {"browser": "owned"})
                output.mkdir()
                image = output / replay["desktop_png"]
                viewport = manifest["desktop_viewport"]
                image.write_bytes(bytes.fromhex("89504e470d0a1a0a0000000d49484452")
                                  + viewport["width"].to_bytes(4, "big")
                                  + viewport["height"].to_bytes(4, "big") + bytes(9))
                control = dict(stage=replay["stage"], viewport=viewport, mobile=False, ready=True,
                               filter=replay["representative_filter"], reset=True,
                               native_run=replay["native_run"], rows=replay["expected_rows"])
                report = dict(
                    status="passed", source={"commit": self.head}, verifiedAssets=list(assets.values()),
                    tools=dict(platform="linux", arch="x64", node=dispatch.NODE,
                               playwright=dispatch.PLAYWRIGHT, browser=pins["chromium"]),
                    captures=[dict(path=image.name, dimensions=viewport, viewport=viewport,
                                   stage=replay["stage"], native_run=replay["native_run"],
                                   source_path=source_path, url=f"{origin}/{source_path}",
                                   bytes=image.stat().st_size, sha256=dispatch.sha(image))],
                    controls=[control, {**control, "mobile": True,
                                        "viewport": {"width": 390, "height": 844}}],
                )
                dispatch.json_write(output / "capture-audit.json", report)

            with (patch.dict(os.environ, {"DISPATCH_EVIDENCE": str(evidence), "GITHUB_SHA": self.head}),
                  patch.object(dispatch, "capture_browser_environment",
                               return_value={"browser": "owned"}),
                  patch.object(dispatch.subprocess, "Popen", return_value=server) as serve,
                  patch.object(dispatch.urllib.request, "build_opener", return_value=opener),
                  patch.object(dispatch, "stop_server") as stop,
                  patch.object(dispatch, "run", side_effect=capture) as driver):
                dispatch.capture_replays(self.head, tools, summary, output, evidence / "alias")
            driver.assert_called_once()
            stop.assert_called_once_with(server)
            self.assertIn(self.head, serve.call_args.args[0])
            self.assertEqual(opener.open.call_args.args[0].full_url, f"{origin}/{source_path}")
            proof = json.loads((output / "manifest.json").read_text())
            self.assertEqual(proof["mode"], mode)
            self.assertEqual(proof["capture_manifest_sha256"],
                             dispatch.sha(dispatch.SOURCE_POSITIVE_REPLAY_MANIFEST))
            self.assertEqual(len(proof["captures"]), 1)
            self.assertEqual(len(proof["controls"]), 2)
            self.assertIs(proof["eligible_native_result"], False)
            self.assertIs(proof["eligible_final_verdict"], False)

    def test_source_positive_capture02_preserves_eleven_routes_and_static_scope(self):
        mode = SOURCE_POSITIVE_REPLAY_SECOND_MODE
        self.assertEqual(dispatch.MODES[:11], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE,
        ))
        self.assertEqual(getattr(dispatch, "SOURCE_POSITIVE_REPLAY_SECOND_MODE", None), mode)
        self.assert_mode_first_push_and_selector(mode, 11)
        self.assertEqual(dispatch.RUNNER_IMAGES[mode], "ubuntu-22.04")
        self.assertNotIn(mode, dispatch.CURRENT_NATIVE_INPUTS)
        self.assertEqual((dispatch.CONFIG / f"{mode}-policy.json").read_bytes(),
                         (dispatch.CONFIG / "capture056-attempt06-policy.json").read_bytes())
        self.assertEqual(dispatch.SOURCE_POSITIVE_REPLAY_SECOND_MANIFEST,
                         dispatch.CONFIG / f"{mode}-manifest.json")
        original = dispatch.load_replay_manifest(SOURCE_POSITIVE_REPLAY_MODE)
        successor = dispatch.load_replay_manifest(mode)
        self.assertEqual(successor["mode"], mode)
        self.assertEqual(successor["distinct_paths"], 6)
        self.assertEqual(successor["replays"], original["replays"])
        self.assertEqual(successor["mobile_overflow_only"], original["mobile_overflow_only"])
        self.assertEqual(dispatch.replay_asset_index(successor), dispatch.replay_asset_index(original))

    def test_source_positive_capture02_hydrates_the_same_six_static_inputs(self):
        with patch.dict(globals(), SOURCE_POSITIVE_REPLAY_MODE=SOURCE_POSITIVE_REPLAY_SECOND_MODE):
            self.test_source_positive_capture_hydrates_only_current_static_inputs()

    def test_source_positive_capture02_has_three_guarded_phases_and_owned_alias(self):
        with patch.dict(globals(), SOURCE_POSITIVE_REPLAY_MODE=SOURCE_POSITIVE_REPLAY_SECOND_MODE):
            self.test_source_positive_capture_has_three_guarded_phases_and_owned_execution_alias()

    def test_gnss_replay_keeps_existing_routes_and_requires_exact_first_push(self):
        self.assertEqual(dispatch.MODES[:14], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE,
        ))
        self.assertEqual(dispatch.GNSS_REPLAY_MODE, GNSS_REPLAY_MODE)
        self.assert_mode_first_push_and_selector(GNSS_REPLAY_MODE, 14)
        self.assertEqual(dispatch.RUNNER_IMAGES[GNSS_REPLAY_MODE], "ubuntu-22.04")
        self.assertNotIn(GNSS_REPLAY_MODE, dispatch.CURRENT_NATIVE_INPUTS)
        self.assertNotIn(GNSS_REPLAY_MODE, dispatch.SINGLE_REPLAY_MODES)
        policy = dispatch.CONFIG / f"{GNSS_REPLAY_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{CAPTURE_AUTH_MODE}-policy.json").read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575")

    def test_gnss_replay_manifest_binds_six_exact_assets_and_rejects_scope_drift(self):
        manifest = dispatch.load_replay_manifest(GNSS_REPLAY_MODE)
        self.assertEqual(dispatch.GNSS_REPLAY_MANIFEST,
                         dispatch.CONFIG / f"{GNSS_REPLAY_MODE}-manifest.json")
        self.assertEqual(manifest["mode"], GNSS_REPLAY_MODE)
        self.assertEqual(manifest["distinct_paths"], 6)
        self.assertEqual(manifest["distinct_bytes"], 38439)
        self.assertEqual(manifest["mobile_overflow_only"],
                         {"stage_suffix": "067", "width": 390, "height": 844})
        replay, = manifest["replays"]
        self.assertEqual((replay["stage"], replay["native_run"], replay["expected_rows"],
                          replay["representative_filter"], replay["desktop_png"]),
                         (GNSS_REPLAY_STAGE, 47842641817, 5, "Euclidean extent error", "067-desktop.png"))
        base = f"research/evidence/{GNSS_REPLAY_STAGE}"
        self.assertCountEqual([row["path"] for row in replay["viewer_inputs"]],
                              [f"{base}/visualization/{name}"
                               for name in ("replay.html", "data.json", "summary.svg")])
        self.assertEqual([row["path"] for row in replay["raw_fetch_inputs"]],
                         [f"{base}/attempt01/{name}"
                          for name in ("manifest.json", "gnss-finish.json", "gnss-finish.brep")])
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "manifest.json"
            for defect in ("native-run", "raw-source", "size", "digest"):
                with self.subTest(defect=defect):
                    changed = json.loads(json.dumps(manifest))
                    case = changed["replays"][0]
                    raw = case["raw_fetch_inputs"][1]
                    if defect == "native-run":
                        case["native_run"] = 47820536880
                    elif defect == "raw-source":
                        raw["path"] = f"{base}/attempt01/substitute-report.json"
                    elif defect == "size":
                        raw["bytes"] += 1
                        changed["distinct_bytes"] += 1
                    else:
                        raw["sha256"] = "0" * 64
                    candidate.write_text(json.dumps(changed))
                    with patch.object(dispatch, "GNSS_REPLAY_MANIFEST", candidate):
                        with self.assertRaises(ValueError):
                            dispatch.load_replay_manifest(GNSS_REPLAY_MODE)

    def test_gnss_replay_hydrates_only_the_explicit_static_closure(self):
        with patch.dict(globals(), SOURCE_POSITIVE_REPLAY_MODE=GNSS_REPLAY_MODE):
            self.test_source_positive_capture_hydrates_only_current_static_inputs()

    def test_gnss_replay_uses_authenticated_history_and_three_guarded_capture_phases(self):
        self.assert_missing_history_token(GNSS_REPLAY_MODE)
        receipt_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        branch = f"dispatch/mechanical-r2/{GNSS_REPLAY_MODE}"
        current = dict(id=20, head_branch=branch, head_sha=self.head, event="push")
        response = io.BytesIO(json.dumps({"total_count": 1, "workflow_runs": [current]}).encode())
        with (patch.object(dispatch, "open_authenticated_history", return_value=response) as opener,
              patch.object(dispatch.urllib.request, "urlopen") as anonymous):
            dispatch.read_run_history(branch, self.head, 20, receipt_dir, token="fixture-history")
        anonymous.assert_not_called()
        opener.assert_called_once()
        request = opener.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-history")
        self.assertIn(branch.replace("/", "%2F"), request.full_url)
        self.assertNotIn("fixture-history", (receipt_dir / "workflow-history.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(GNSS_REPLAY_MODE, "22.04", Path(directory))

    def test_gnss_replay_capture_proof_rejects_wrong_run_controls_and_image(self):
        manifest = dispatch.load_replay_manifest(GNSS_REPLAY_MODE)
        replay, = manifest["replays"]
        viewport = manifest["desktop_viewport"]
        origin = f"http://127.0.0.1:{dispatch.PORT}"
        source_path = f"research/evidence/{GNSS_REPLAY_STAGE}/visualization/replay.html"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            image = output / replay["desktop_png"]
            original = (bytes.fromhex("89504e470d0a1a0a0000000d49484452")
                        + viewport["width"].to_bytes(4, "big")
                        + viewport["height"].to_bytes(4, "big") + bytes(9))
            image.write_bytes(original)
            control = dict(stage=GNSS_REPLAY_STAGE, viewport=viewport, mobile=False, ready=True,
                           filter="Euclidean extent error", reset=True, native_run=47842641817, rows=5)
            report = dict(
                status="passed", source={"commit": self.head},
                verifiedAssets=list(dispatch.replay_asset_index(manifest).values()),
                tools=dict(platform="linux", arch="x64", node=dispatch.NODE,
                           playwright=dispatch.PLAYWRIGHT, browser="161.0.8206.0"),
                captures=[dict(path=image.name, dimensions=viewport, viewport=viewport,
                               stage=GNSS_REPLAY_STAGE, native_run=47842641817,
                               source_path=source_path, url=f"{origin}/{source_path}",
                               bytes=len(original), sha256=hashlib.sha256(original).hexdigest())],
                controls=[control, {**control, "mobile": True, "viewport": {"width": 390, "height": 844}}],
            )
            pins = {"chromium": "161.0.8206.0"}
            dispatch.verify_replay_capture(output, report, self.head, origin, manifest, pins)
            for defect in ("source", "run", "control", "asset", "png"):
                with self.subTest(defect=defect):
                    altered = json.loads(json.dumps(report))
                    if defect == "source":
                        altered["source"]["commit"] = self.parent
                    elif defect == "run":
                        altered["captures"][0]["native_run"] = 47820536880
                    elif defect == "control":
                        altered["controls"].pop()
                    elif defect == "asset":
                        altered["verifiedAssets"][0]["sha256"] = "0" * 64
                    else:
                        image.write_bytes(original[:-1] + b"x")
                    with self.assertRaises(ValueError):
                        dispatch.verify_replay_capture(output, altered, self.head, origin, manifest, pins)

    def test_pcb8_replay_keeps_existing_routes_and_requires_exact_first_push(self):
        self.assertEqual(dispatch.MODES[:16], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE, GNSS_REPLAY_MODE, PCB8_RELIEF_MODE,
        ))
        self.assertEqual(dispatch.PCB8_REPLAY_MODE, PCB8_REPLAY_MODE)
        self.assert_mode_first_push_and_selector(PCB8_REPLAY_MODE, 16)
        self.assertEqual(dispatch.RUNNER_IMAGES[PCB8_REPLAY_MODE], "ubuntu-22.04")
        self.assertNotIn(PCB8_REPLAY_MODE, dispatch.CURRENT_NATIVE_INPUTS)
        self.assertNotIn(PCB8_REPLAY_MODE, dispatch.SINGLE_REPLAY_MODES)
        self.assertIn(PCB8_REPLAY_MODE, dispatch.REPLAY_MODES)
        self.assertEqual(dispatch.sha(dispatch.CHROMIUM_PIN),
                         "b81a921bf4ccb2ee3a0a91a1833fa80fa51547c05458c0648297a413c696fbb4")
        policy = dispatch.CONFIG / f"{PCB8_REPLAY_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{CAPTURE_AUTH_MODE}-policy.json").read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575")

    def test_pcb8_replay_manifest_binds_six_exact_assets_and_rejects_scope_drift(self):
        manifest = dispatch.load_replay_manifest(PCB8_REPLAY_MODE)
        self.assertEqual(dispatch.PCB8_REPLAY_MANIFEST,
                         dispatch.CONFIG / f"{PCB8_REPLAY_MODE}-manifest.json")
        self.assertEqual(dispatch.PCB8_REPLAY_MANIFEST_SHA256,
                         "077220cd28cc310162320df9949b4deb6989005c1d0472b677aa332dcc72f77d")
        self.assertEqual(dispatch.sha(dispatch.PCB8_REPLAY_MANIFEST), dispatch.PCB8_REPLAY_MANIFEST_SHA256)
        self.assertEqual(manifest["mode"], PCB8_REPLAY_MODE)
        self.assertEqual(manifest["largest_file_bytes"], 22255)
        self.assertEqual(manifest["distinct_paths"], 6)
        self.assertEqual(manifest["distinct_bytes"], 44687)
        self.assertEqual(manifest["mobile_overflow_only"],
                         {"stage_suffix": "068", "width": 390, "height": 844})
        replay, = manifest["replays"]
        self.assertEqual((replay["stage"], replay["native_run"], replay["expected_rows"],
                          replay["representative_filter"], replay["desktop_png"]),
                         (PCB8_REPLAY_STAGE, 47874186326, 5, "Nominal guard stop", "068-desktop.png"))
        base = f"research/evidence/{PCB8_REPLAY_STAGE}"
        self.assertCountEqual([row["path"] for row in replay["viewer_inputs"]],
                              [f"{base}/visualization/{name}"
                               for name in ("replay.html", "data.json", "summary.svg")])
        self.assertEqual([row["path"] for row in replay["raw_fetch_inputs"]],
                         [f"{base}/attempt01/{name}"
                          for name in ("observations.json", "manifest.json", "result-index.json")])
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "manifest.json"
            for defect in ("native-run", "raw-source", "size", "digest"):
                with self.subTest(defect=defect):
                    changed = json.loads(json.dumps(manifest))
                    case = changed["replays"][0]
                    raw = case["raw_fetch_inputs"][1]
                    if defect == "native-run":
                        case["native_run"] = 47820536880
                    elif defect == "raw-source":
                        raw["path"] = f"{base}/attempt01/substitute-report.json"
                    elif defect == "size":
                        raw["bytes"] += 1
                        changed["distinct_bytes"] += 1
                    else:
                        raw["sha256"] = "0" * 64
                    candidate.write_text(json.dumps(changed))
                    with patch.object(dispatch, "PCB8_REPLAY_MANIFEST", candidate):
                        with self.assertRaises(ValueError):
                            dispatch.load_replay_manifest(PCB8_REPLAY_MODE)

    def test_pcb8_replay_hydrates_only_the_explicit_static_closure(self):
        mode = PCB8_REPLAY_MODE
        manifest = dispatch.load_replay_manifest(mode)
        paths = {name: row["sha256"] for name, row in dispatch.replay_asset_index(manifest).items()}
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(dispatch, "fetch_blob_paths") as fetched,
              patch.object(dispatch, "run") as execute,
              patch.object(dispatch.subprocess, "run") as sparse):
            summary = Path(directory)
            dispatch.hydrate(mode, self.head, summary)
            execute.assert_not_called()
            fetched.assert_called_once_with(self.head, sorted(paths))
            sparse.assert_called_once()
            self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                             {*dispatch.BASE_PATHS, *(f"/{path}" for path in paths)})
            self.assertEqual(json.loads((summary / "input-verification.json").read_text()),
                             {"mode": mode, "head": self.head,
                              "eligible_final_verdict": False, "hashes": paths})

    def test_pcb8_replay_uses_authenticated_history_and_three_guarded_capture_phases(self):
        self.assert_missing_history_token(PCB8_REPLAY_MODE)
        receipt_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        branch = f"dispatch/mechanical-r2/{PCB8_REPLAY_MODE}"
        current = dict(id=20, head_branch=branch, head_sha=self.head, event="push")
        response = io.BytesIO(json.dumps({"total_count": 1, "workflow_runs": [current]}).encode())
        with (patch.object(dispatch, "open_authenticated_history", return_value=response) as opener,
              patch.object(dispatch.urllib.request, "urlopen") as anonymous):
            dispatch.read_run_history(branch, self.head, 20, receipt_dir, token="fixture-history")
        anonymous.assert_not_called()
        opener.assert_called_once()
        request = opener.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-history")
        self.assertIn(branch.replace("/", "%2F"), request.full_url)
        self.assertNotIn("fixture-history", (receipt_dir / "workflow-history.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(PCB8_REPLAY_MODE, "22.04", Path(directory))

    def test_pcb8_replay_capture_proof_rejects_wrong_run_controls_and_image(self):
        manifest = dispatch.load_replay_manifest(PCB8_REPLAY_MODE)
        replay, = manifest["replays"]
        viewport = manifest["desktop_viewport"]
        origin = f"http://127.0.0.1:{dispatch.PORT}"
        source_path = f"research/evidence/{PCB8_REPLAY_STAGE}/visualization/replay.html"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            image = output / replay["desktop_png"]
            original = (bytes.fromhex("89504e470d0a1a0a0000000d49484452")
                        + viewport["width"].to_bytes(4, "big")
                        + viewport["height"].to_bytes(4, "big") + bytes(9))
            image.write_bytes(original)
            control = dict(stage=PCB8_REPLAY_STAGE, viewport=viewport, mobile=False, ready=True,
                           filter="Nominal guard stop", reset=True, native_run=47874186326, rows=5)
            report = dict(
                status="passed", source={"commit": self.head},
                verifiedAssets=list(dispatch.replay_asset_index(manifest).values()),
                tools=dict(platform="linux", arch="x64", node=dispatch.NODE,
                           playwright=dispatch.PLAYWRIGHT, browser="161.0.8206.0"),
                captures=[dict(path=image.name, dimensions=viewport, viewport=viewport,
                               stage=PCB8_REPLAY_STAGE, native_run=47874186326,
                               source_path=source_path, url=f"{origin}/{source_path}",
                               bytes=len(original), sha256=hashlib.sha256(original).hexdigest())],
                controls=[control, {**control, "mobile": True, "viewport": {"width": 390, "height": 844}}],
            )
            pins = {"chromium": "161.0.8206.0"}
            dispatch.verify_replay_capture(output, report, self.head, origin, manifest, pins)
            for defect in ("source", "run", "control", "asset", "png"):
                with self.subTest(defect=defect):
                    altered = json.loads(json.dumps(report))
                    if defect == "source":
                        altered["source"]["commit"] = self.parent
                    elif defect == "run":
                        altered["captures"][0]["native_run"] = 47820536880
                    elif defect == "control":
                        altered["controls"].pop()
                    elif defect == "asset":
                        altered["verifiedAssets"][0]["sha256"] = "0" * 64
                    else:
                        image.write_bytes(original[:-1] + b"x")
                    with self.assertRaises(ValueError):
                        dispatch.verify_replay_capture(output, altered, self.head, origin, manifest, pins)

    def test_pcb8_topology_replay_keeps_existing_routes_and_requires_exact_first_push(self):
        self.assertEqual(dispatch.MODES[:18], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE, GNSS_REPLAY_MODE, PCB8_RELIEF_MODE, PCB8_REPLAY_MODE, PCB8_TOPOLOGY_MODE,
        ))
        self.assertEqual(dispatch.PCB8_TOPOLOGY_REPLAY_MODE, PCB8_TOPOLOGY_REPLAY_MODE)
        self.assert_mode_first_push_and_selector(PCB8_TOPOLOGY_REPLAY_MODE, 18)
        self.assertEqual(dispatch.RUNNER_IMAGES[PCB8_TOPOLOGY_REPLAY_MODE], "ubuntu-22.04")
        self.assertNotIn(PCB8_TOPOLOGY_REPLAY_MODE, dispatch.CURRENT_NATIVE_INPUTS)
        self.assertNotIn(PCB8_TOPOLOGY_REPLAY_MODE, dispatch.SINGLE_REPLAY_MODES)
        self.assertIn(PCB8_TOPOLOGY_REPLAY_MODE, dispatch.REPLAY_MODES)
        self.assertEqual(dispatch.sha(dispatch.CHROMIUM_PIN),
                         "b81a921bf4ccb2ee3a0a91a1833fa80fa51547c05458c0648297a413c696fbb4")
        policy = dispatch.CONFIG / f"{PCB8_TOPOLOGY_REPLAY_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{CAPTURE_AUTH_MODE}-policy.json").read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575")

    def test_pcb8_topology_replay_manifest_binds_six_exact_assets_and_rejects_scope_drift(self):
        manifest = dispatch.load_replay_manifest(PCB8_TOPOLOGY_REPLAY_MODE)
        self.assertEqual(dispatch.PCB8_TOPOLOGY_REPLAY_MANIFEST,
                         dispatch.CONFIG / f"{PCB8_TOPOLOGY_REPLAY_MODE}-manifest.json")
        self.assertEqual(dispatch.PCB8_TOPOLOGY_REPLAY_MANIFEST_SHA256,
                         "640579b3e967697b0c01ac5449e500eb0d41787521eae8560e234d973548df2a")
        self.assertEqual(dispatch.sha(dispatch.PCB8_TOPOLOGY_REPLAY_MANIFEST), dispatch.PCB8_TOPOLOGY_REPLAY_MANIFEST_SHA256)
        self.assertEqual(manifest["mode"], PCB8_TOPOLOGY_REPLAY_MODE)
        self.assertEqual(manifest["largest_file_bytes"], 24395)
        self.assertEqual(manifest["distinct_paths"], 6)
        self.assertEqual(manifest["distinct_bytes"], 60170)
        self.assertEqual(manifest["mobile_overflow_only"],
                         {"stage_suffix": "069", "width": 390, "height": 844})
        replay, = manifest["replays"]
        self.assertEqual((replay["stage"], replay["native_run"], replay["expected_rows"],
                          replay["representative_filter"], replay["desktop_png"]),
                         (PCB8_TOPOLOGY_REPLAY_STAGE, 47899067762, 7, "Failed E5 criterion", "069-desktop.png"))
        base = f"research/evidence/{PCB8_TOPOLOGY_REPLAY_STAGE}"
        self.assertCountEqual([row["path"] for row in replay["viewer_inputs"]],
                              [f"{base}/visualization/{name}"
                               for name in ("replay.html", "data.json", "summary.svg")])
        self.assertEqual([row["path"] for row in replay["raw_fetch_inputs"]],
                         [f"{base}/attempt01/{name}"
                          for name in ("band-0-entire-tray-intersection-census.json.gz", "manifest.json", "result-index.json")])
        self.assertEqual(replay["interactive_proof"], replay["raw_fetch_inputs"][0])
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "manifest.json"
            for defect in ("native-run", "raw-source", "size", "digest", "interactive-proof", "legacy-gzip"):
                with self.subTest(defect=defect):
                    changed = json.loads(json.dumps(manifest))
                    case = changed["replays"][0]
                    raw = case["raw_fetch_inputs"][1]
                    if defect == "native-run":
                        case["native_run"] = 47820536880
                    elif defect == "raw-source":
                        raw["path"] = f"{base}/attempt01/substitute-report.json"
                    elif defect == "size":
                        raw["bytes"] += 1
                        changed["distinct_bytes"] += 1
                    elif defect == "digest":
                        raw["sha256"] = "0" * 64
                    elif defect == "interactive-proof":
                        case["interactive_proof"] = case["raw_fetch_inputs"][2]
                    else:
                        raw["path"] = f"{base}/attempt01/unrelated.json.gz"
                        case["interactive_proof"] = raw
                    candidate.write_text(json.dumps(changed))
                    with patch.object(dispatch, "PCB8_TOPOLOGY_REPLAY_MANIFEST", candidate):
                        with self.assertRaises(ValueError):
                            dispatch.load_replay_manifest(PCB8_TOPOLOGY_REPLAY_MODE)
                        if defect in ("native-run", "raw-source", "size", "interactive-proof", "legacy-gzip"):
                            # Exercise scope rules separately from the immutable manifest digest.
                            changed_digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
                            with patch.object(dispatch, "PCB8_TOPOLOGY_REPLAY_MANIFEST_SHA256", changed_digest):
                                with self.assertRaises(ValueError):
                                    dispatch.load_replay_manifest(PCB8_TOPOLOGY_REPLAY_MODE)

            legacy = dispatch.load_replay_manifest(PCB8_REPLAY_MODE)
            for defect in ("gzip", "unexpected-proof"):
                with self.subTest(legacy=defect):
                    altered = json.loads(json.dumps(legacy))
                    replay = altered["replays"][0]
                    if defect == "gzip":
                        replay["raw_fetch_inputs"][0]["path"] += ".gz"
                    else:
                        replay["interactive_proof"] = replay["raw_fetch_inputs"][0]
                    candidate.write_text(json.dumps(altered))
                    with (patch.object(dispatch, "PCB8_REPLAY_MANIFEST", candidate),
                          patch.object(dispatch, "PCB8_REPLAY_MANIFEST_SHA256",
                                       hashlib.sha256(candidate.read_bytes()).hexdigest())):
                        with self.assertRaises(ValueError):
                            dispatch.load_replay_manifest(PCB8_REPLAY_MODE)

    def test_pcb8_topology_replay_hydrates_only_the_explicit_static_closure(self):
        mode = PCB8_TOPOLOGY_REPLAY_MODE
        manifest = dispatch.load_replay_manifest(mode)
        paths = {name: row["sha256"] for name, row in dispatch.replay_asset_index(manifest).items()}
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(dispatch, "fetch_blob_paths") as fetched,
              patch.object(dispatch, "run") as execute,
              patch.object(dispatch.subprocess, "run") as sparse):
            summary = Path(directory)
            dispatch.hydrate(mode, self.head, summary)
            execute.assert_not_called()
            fetched.assert_called_once_with(self.head, sorted(paths))
            sparse.assert_called_once()
            self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                             {*dispatch.BASE_PATHS, *(f"/{path}" for path in paths)})
            self.assertEqual(json.loads((summary / "input-verification.json").read_text()),
                             {"mode": mode, "head": self.head,
                              "eligible_final_verdict": False, "hashes": paths})

    def test_pcb8_topology_replay_uses_authenticated_history_and_three_guarded_capture_phases(self):
        self.assert_missing_history_token(PCB8_TOPOLOGY_REPLAY_MODE)
        receipt_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        branch = f"dispatch/mechanical-r2/{PCB8_TOPOLOGY_REPLAY_MODE}"
        current = dict(id=20, head_branch=branch, head_sha=self.head, event="push")
        response = io.BytesIO(json.dumps({"total_count": 1, "workflow_runs": [current]}).encode())
        with (patch.object(dispatch, "open_authenticated_history", return_value=response) as opener,
              patch.object(dispatch.urllib.request, "urlopen") as anonymous):
            dispatch.read_run_history(branch, self.head, 20, receipt_dir, token="fixture-history")
        anonymous.assert_not_called()
        opener.assert_called_once()
        request = opener.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-history")
        self.assertIn(branch.replace("/", "%2F"), request.full_url)
        self.assertNotIn("fixture-history", (receipt_dir / "workflow-history.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(PCB8_TOPOLOGY_REPLAY_MODE, "22.04", Path(directory))

    def test_pcb8_topology_replay_capture_proof_rejects_wrong_run_controls_and_image(self):
        manifest = dispatch.load_replay_manifest(PCB8_TOPOLOGY_REPLAY_MODE)
        replay, = manifest["replays"]
        viewport = manifest["desktop_viewport"]
        origin = f"http://127.0.0.1:{dispatch.PORT}"
        source_path = f"research/evidence/{PCB8_TOPOLOGY_REPLAY_STAGE}/visualization/replay.html"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            image = output / replay["desktop_png"]
            original = (bytes.fromhex("89504e470d0a1a0a0000000d49484452")
                        + viewport["width"].to_bytes(4, "big")
                        + viewport["height"].to_bytes(4, "big") + bytes(9))
            image.write_bytes(original)
            control = dict(stage=PCB8_TOPOLOGY_REPLAY_STAGE, viewport=viewport, mobile=False, ready=True,
                           filter="Failed E5 criterion", reset=True, native_run=47899067762, rows=7)
            control.update(reset_method="button", interactive_proof={
                **replay["interactive_proof"], "status": "verified", "verified_requests": 1,
            })
            report = dict(
                status="passed", source={"commit": self.head},
                verifiedAssets=list(dispatch.replay_asset_index(manifest).values()),
                tools=dict(platform="linux", arch="x64", node=dispatch.NODE,
                           playwright=dispatch.PLAYWRIGHT, browser="161.0.8206.0"),
                captures=[dict(path=image.name, dimensions=viewport, viewport=viewport,
                               stage=PCB8_TOPOLOGY_REPLAY_STAGE, native_run=47899067762,
                               source_path=source_path, url=f"{origin}/{source_path}",
                               bytes=len(original), sha256=hashlib.sha256(original).hexdigest())],
                controls=[control, {**control, "mobile": True, "viewport": {"width": 390, "height": 844}}],
            )
            pins = {"chromium": "161.0.8206.0"}
            dispatch.verify_replay_capture(output, report, self.head, origin, manifest, pins)
            for defect in ("source", "run", "control", "asset", "png", "proof-count", "proof-sha", "button-reset"):
                with self.subTest(defect=defect):
                    image.write_bytes(original)
                    altered = json.loads(json.dumps(report))
                    if defect == "source":
                        altered["source"]["commit"] = self.parent
                    elif defect == "run":
                        altered["captures"][0]["native_run"] = 47820536880
                    elif defect == "control":
                        altered["controls"].pop()
                    elif defect == "asset":
                        altered["verifiedAssets"][0]["sha256"] = "0" * 64
                    elif defect == "proof-count":
                        altered["controls"][1]["interactive_proof"]["verified_requests"] = 0
                    elif defect == "proof-sha":
                        altered["controls"][0]["interactive_proof"]["sha256"] = "0" * 64
                    elif defect == "button-reset":
                        altered["controls"][0]["reset_method"] = "programmatic-select"
                    else:
                        image.write_bytes(original[:-1] + b"x")
                    with self.assertRaises(ValueError):
                        dispatch.verify_replay_capture(output, altered, self.head, origin, manifest, pins)

    def test_pcb8_local_trim_replay_keeps_existing_routes_and_requires_exact_first_push(self):
        self.assertEqual(dispatch.MODES[:20], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE, GNSS_REPLAY_MODE, PCB8_RELIEF_MODE, PCB8_REPLAY_MODE, PCB8_TOPOLOGY_MODE,
            PCB8_TOPOLOGY_REPLAY_MODE, PCB8_LOCAL_TRIM_MODE,
        ))
        self.assertEqual(dispatch.PCB8_LOCAL_TRIM_REPLAY_MODE, PCB8_LOCAL_TRIM_REPLAY_MODE)
        self.assert_mode_first_push_and_selector(PCB8_LOCAL_TRIM_REPLAY_MODE, 20)
        self.assertEqual(dispatch.RUNNER_IMAGES[PCB8_LOCAL_TRIM_REPLAY_MODE], "ubuntu-22.04")
        self.assertNotIn(PCB8_LOCAL_TRIM_REPLAY_MODE, dispatch.CURRENT_NATIVE_INPUTS)
        self.assertNotIn(PCB8_LOCAL_TRIM_REPLAY_MODE, dispatch.SINGLE_REPLAY_MODES)
        self.assertIn(PCB8_LOCAL_TRIM_REPLAY_MODE, dispatch.REPLAY_MODES)
        self.assertEqual(dispatch.sha(dispatch.CHROMIUM_PIN),
                         "b81a921bf4ccb2ee3a0a91a1833fa80fa51547c05458c0648297a413c696fbb4")
        policy = dispatch.CONFIG / f"{PCB8_LOCAL_TRIM_REPLAY_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{CAPTURE_AUTH_MODE}-policy.json").read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575")

    def test_pcb8_local_trim_replay_manifest_binds_six_exact_assets_and_rejects_scope_drift(self):
        manifest = dispatch.load_replay_manifest(PCB8_LOCAL_TRIM_REPLAY_MODE)
        self.assertEqual(dispatch.PCB8_LOCAL_TRIM_REPLAY_MANIFEST,
                         dispatch.CONFIG / f"{PCB8_LOCAL_TRIM_REPLAY_MODE}-manifest.json")
        self.assertEqual(dispatch.PCB8_LOCAL_TRIM_REPLAY_MANIFEST_SHA256,
                         "288389804f0040a62a09b6750570099116f827ffbe296307f8e5365c90f967ce")
        self.assertEqual(dispatch.sha(dispatch.PCB8_LOCAL_TRIM_REPLAY_MANIFEST), dispatch.PCB8_LOCAL_TRIM_REPLAY_MANIFEST_SHA256)
        self.assertEqual(manifest["mode"], PCB8_LOCAL_TRIM_REPLAY_MODE)
        self.assertEqual(manifest["largest_file_bytes"], 58890)
        self.assertEqual(manifest["distinct_paths"], 6)
        self.assertEqual(manifest["distinct_bytes"], 139618)
        self.assertEqual(manifest["mobile_overflow_only"],
                         {"stage_suffix": "070", "width": 390, "height": 844})
        replay, = manifest["replays"]
        self.assertEqual((replay["stage"], replay["native_run"], replay["expected_rows"],
                          replay["representative_filter"], replay["desktop_png"]),
                         (PCB8_LOCAL_TRIM_REPLAY_STAGE, 47936545214, 8, "E6 exact UV closure", "070-desktop.png"))
        base = f"research/evidence/{PCB8_LOCAL_TRIM_REPLAY_STAGE}"
        self.assertCountEqual([row["path"] for row in replay["viewer_inputs"]],
                              [f"{base}/visualization/{name}"
                               for name in ("replay.html", "data.json", "summary.svg")])
        self.assertEqual([row["path"] for row in replay["raw_fetch_inputs"]],
                         [f"{base}/attempt01/{name}"
                          for name in ("attempted-manifest.json.gz", "manifest.json", "result-index.json")])
        self.assertEqual(replay["interactive_proof"], replay["raw_fetch_inputs"][0])
        self.assertEqual(replay["interactive_proof"], {
            "path": f"{base}/attempt01/attempted-manifest.json.gz",
            "bytes": 47775,
            "sha256": "4aab7a1d26886ce8cb11a9528a702addddf0a178a1510e2c9f751b1511ef4760",
        })
        self.assertEqual(manifest["input_reference_commits"], {
            "native_marker": "1c68f1ca086bceda62255f7249339a01ad04b3ee",
            "native_source_parent": "7e5938207ea12d3c9daca1c7dca22583501becae",
            "raw_evidence_source": "9e58ecc18aa3e9343e44ec21579bdc3746e5b613",
            "display_source": "bdd8926aee70a81a95927499b401881db18606b3",
        })
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "manifest.json"
            for defect in ("native-run", "raw-source", "size", "digest", "interactive-proof", "legacy-gzip", "raw-commit", "proof-digest"):
                with self.subTest(defect=defect):
                    changed = json.loads(json.dumps(manifest))
                    case = changed["replays"][0]
                    raw = case["raw_fetch_inputs"][1]
                    if defect == "native-run":
                        case["native_run"] = 47820536880
                    elif defect == "raw-source":
                        raw["path"] = f"{base}/attempt01/substitute-report.json"
                    elif defect == "size":
                        raw["bytes"] += 1
                        changed["distinct_bytes"] += 1
                    elif defect == "digest":
                        raw["sha256"] = "0" * 64
                    elif defect == "interactive-proof":
                        case["interactive_proof"] = case["raw_fetch_inputs"][2]
                    elif defect == "raw-commit":
                        changed["input_reference_commits"]["raw_evidence_source"] = "0" * 40
                    elif defect == "proof-digest":
                        case["raw_fetch_inputs"][0]["sha256"] = "1" * 64
                        case["interactive_proof"]["sha256"] = "1" * 64
                    else:
                        raw["path"] = f"{base}/attempt01/unrelated.json.gz"
                        case["interactive_proof"] = raw
                    candidate.write_text(json.dumps(changed))
                    with patch.object(dispatch, "PCB8_LOCAL_TRIM_REPLAY_MANIFEST", candidate):
                        with self.assertRaises(ValueError):
                            dispatch.load_replay_manifest(PCB8_LOCAL_TRIM_REPLAY_MODE)
                        if defect in ("native-run", "raw-source", "size", "interactive-proof", "legacy-gzip", "raw-commit", "proof-digest"):
                            # Exercise scope rules separately from the immutable manifest digest.
                            changed_digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
                            with patch.object(dispatch, "PCB8_LOCAL_TRIM_REPLAY_MANIFEST_SHA256", changed_digest):
                                with self.assertRaises(ValueError):
                                    dispatch.load_replay_manifest(PCB8_LOCAL_TRIM_REPLAY_MODE)

    def test_pcb8_local_trim_replay_hydrates_only_the_explicit_static_closure(self):
        mode = PCB8_LOCAL_TRIM_REPLAY_MODE
        manifest = dispatch.load_replay_manifest(mode)
        paths = {name: row["sha256"] for name, row in dispatch.replay_asset_index(manifest).items()}
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(dispatch, "fetch_blob_paths") as fetched,
              patch.object(dispatch, "run") as execute,
              patch.object(dispatch.subprocess, "run") as sparse):
            summary = Path(directory)
            dispatch.hydrate(mode, self.head, summary)
            execute.assert_not_called()
            fetched.assert_called_once_with(self.head, sorted(paths))
            sparse.assert_called_once()
            self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                             {*dispatch.BASE_PATHS, *(f"/{path}" for path in paths)})
            self.assertEqual(json.loads((summary / "input-verification.json").read_text()),
                             {"mode": mode, "head": self.head,
                              "eligible_final_verdict": False, "hashes": paths})

    def test_pcb8_local_trim_replay_uses_authenticated_history_and_three_guarded_capture_phases(self):
        self.assert_missing_history_token(PCB8_LOCAL_TRIM_REPLAY_MODE)
        receipt_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        branch = f"dispatch/mechanical-r2/{PCB8_LOCAL_TRIM_REPLAY_MODE}"
        current = dict(id=20, head_branch=branch, head_sha=self.head, event="push")
        response = io.BytesIO(json.dumps({"total_count": 1, "workflow_runs": [current]}).encode())
        with (patch.object(dispatch, "open_authenticated_history", return_value=response) as opener,
              patch.object(dispatch.urllib.request, "urlopen") as anonymous):
            dispatch.read_run_history(branch, self.head, 20, receipt_dir, token="fixture-history")
        anonymous.assert_not_called()
        opener.assert_called_once()
        request = opener.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-history")
        self.assertIn(branch.replace("/", "%2F"), request.full_url)
        self.assertNotIn("fixture-history", (receipt_dir / "workflow-history.json").read_text())
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(PCB8_LOCAL_TRIM_REPLAY_MODE, "22.04", Path(directory))

    def test_pcb8_local_trim_replay_capture_proof_rejects_wrong_run_controls_and_image(self):
        manifest = dispatch.load_replay_manifest(PCB8_LOCAL_TRIM_REPLAY_MODE)
        replay, = manifest["replays"]
        viewport = manifest["desktop_viewport"]
        origin = f"http://127.0.0.1:{dispatch.PORT}"
        source_path = f"research/evidence/{PCB8_LOCAL_TRIM_REPLAY_STAGE}/visualization/replay.html"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            image = output / replay["desktop_png"]
            original = (bytes.fromhex("89504e470d0a1a0a0000000d49484452")
                        + viewport["width"].to_bytes(4, "big")
                        + viewport["height"].to_bytes(4, "big") + bytes(9))
            image.write_bytes(original)
            control = dict(stage=PCB8_LOCAL_TRIM_REPLAY_STAGE, viewport=viewport, mobile=False, ready=True,
                           filter="E6 exact UV closure", reset=True, native_run=47936545214, rows=8)
            control.update(reset_method="button", interactive_proof={
                **replay["interactive_proof"], "status": "verified", "verified_requests": 1,
            })
            report = dict(
                status="passed", source={"commit": self.head},
                verifiedAssets=list(dispatch.replay_asset_index(manifest).values()),
                tools=dict(platform="linux", arch="x64", node=dispatch.NODE,
                           playwright=dispatch.PLAYWRIGHT, browser="161.0.8206.0"),
                captures=[dict(path=image.name, dimensions=viewport, viewport=viewport,
                               stage=PCB8_LOCAL_TRIM_REPLAY_STAGE, native_run=47936545214,
                               source_path=source_path, url=f"{origin}/{source_path}",
                               bytes=len(original), sha256=hashlib.sha256(original).hexdigest())],
                controls=[control, {**control, "mobile": True, "viewport": {"width": 390, "height": 844}}],
            )
            pins = {"chromium": "161.0.8206.0"}
            dispatch.verify_replay_capture(output, report, self.head, origin, manifest, pins)
            for defect in ("source", "run", "control", "asset", "png", "proof-count", "proof-sha", "button-reset"):
                with self.subTest(defect=defect):
                    image.write_bytes(original)
                    altered = json.loads(json.dumps(report))
                    if defect == "source":
                        altered["source"]["commit"] = self.parent
                    elif defect == "run":
                        altered["captures"][0]["native_run"] = 47820536880
                    elif defect == "control":
                        altered["controls"].pop()
                    elif defect == "asset":
                        altered["verifiedAssets"][0]["sha256"] = "0" * 64
                    elif defect == "proof-count":
                        altered["controls"][1]["interactive_proof"]["verified_requests"] = 0
                    elif defect == "proof-sha":
                        altered["controls"][0]["interactive_proof"]["sha256"] = "0" * 64
                    elif defect == "button-reset":
                        altered["controls"][0]["reset_method"] = "programmatic-select"
                    else:
                        image.write_bytes(original[:-1] + b"x")
                    with self.assertRaises(ValueError):
                        dispatch.verify_replay_capture(output, altered, self.head, origin, manifest, pins)

    def test_replay_mode_is_a_browser_mode_with_the_existing_chromium_pin(self):
        self.assertEqual(getattr(dispatch, "REPLAY_MODE", None), REPLAY_MODE)
        self.assertNotIn(REPLAY_MODE, dispatch.CURRENT_NATIVE_INPUTS)
        self.assertEqual(hashlib.sha256(dispatch.CHROMIUM_PIN.read_bytes()).hexdigest(),
                         "b81a921bf4ccb2ee3a0a91a1833fa80fa51547c05458c0648297a413c696fbb4")

    def test_replay_manifest_rejects_unsafe_paths_conflicting_hashes_and_incomplete_batch(self):
        load = getattr(dispatch, "load_replay_manifest", None)
        self.assertTrue(callable(load), "Missing static replay manifest validation")
        approved = load()
        self.assertEqual(approved["mode"], REPLAY_MODE)
        self.assertEqual(len(approved["replays"]), 7)
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "manifest.json"
            for defect in ("traversal", "step", "conflicting-hash", "missing-replay"):
                with self.subTest(defect=defect):
                    data = json.loads(json.dumps(approved))
                    raw = data["replays"][0]["raw_fetch_inputs"]
                    if defect == "traversal":
                        raw[0]["path"] = "research/evidence/../../configs/settings.json"
                    elif defect == "step":
                        raw[0]["path"] = "research/evidence/example/assembly.step.gz"
                    elif defect == "conflicting-hash":
                        raw.append({**raw[0], "sha256":
                                    "0" * 64 if raw[0]["sha256"] != "0" * 64 else "1" * 64})
                    else:
                        data["replays"].pop()
                    candidate.write_text(json.dumps(data))
                    with patch.object(dispatch, "REPLAY_MANIFEST", candidate):
                        with self.assertRaises(ValueError):
                            load()

    def test_replay_hydration_only_hashes_current_explicit_static_closure(self):
        self.assertIn(REPLAY_MODE, dispatch.MODES, "Missing replay hydration mode")
        manifest = dispatch.load_replay_manifest()
        expected = {item["path"]: item["sha256"]
                    for replay in manifest["replays"]
                    for field in ("viewer_inputs", "raw_fetch_inputs")
                    for item in replay[field]}
        self.assertEqual(len(expected), 63)
        manifest_path = dispatch.REPLAY_MANIFEST.relative_to(dispatch.ROOT).as_posix()
        self.assertEqual(manifest_path, f"configs/dispatch/{REPLAY_MODE}-manifest.json")
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory)
            with (patch.object(dispatch, "fetch_blob_paths") as blobs,
                  patch.object(dispatch, "run") as commanded,
                  patch.object(dispatch.subprocess, "run") as sparse):
                dispatch.hydrate(REPLAY_MODE, self.head, summary)
            commanded.assert_not_called()
            fetched = set()
            bootstrap = {path.strip("/") for path in dispatch.BASE_PATHS}
            for call in blobs.call_args_list:
                revision, paths = call.args
                self.assertEqual(revision, self.head)
                self.assertTrue(set(paths) <= set(expected) | {manifest_path} | bootstrap)
                fetched.update(paths)
            self.assertTrue(set(expected) <= fetched)
            sparse.assert_called_once()
            self.assertEqual(sparse.call_args.args[0],
                             ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
            patterns = set(sparse.call_args.kwargs["input"].splitlines())
            self.assertTrue({f"/{path}" for path in expected} <= patterns)
            self.assertTrue(patterns <= {f"/{path}" for path in (*expected, manifest_path)}
                            | set(dispatch.BASE_PATHS))
            receipt = json.loads((summary / "input-verification.json").read_text())
            self.assertEqual(receipt["mode"], REPLAY_MODE)
            self.assertEqual(receipt["head"], self.head)
            self.assertIs(receipt["eligible_final_verdict"], False)
            receipt_hashes = receipt["hashes"]
            self.assertEqual({path: digest for path, digest in receipt_hashes.items()
                              if path != manifest_path}, expected)

    def test_replay_dispatch_keeps_three_phases_and_short_alias_around_execution(self):
        self.assertIn(REPLAY_MODE, dispatch.MODES, "Missing replay execution mode")
        message = dispatch.marker_subject(REPLAY_MODE)
        ref = f"refs/heads/dispatch/mechanical-r2/{REPLAY_MODE}"
        request = dict(schema_version=1, mode=REPLAY_MODE, event="push", source_commit=self.parent)
        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory) / "evidence"
            summary, tools, output = (evidence / "summary", evidence / "toolchain",
                                      evidence / "stage" / REPLAY_MODE)
            event_file = Path(directory) / "event.json"
            event_file.write_text(json.dumps({**self.event, "head_commit": {"message": message}}))
            env = {**self.env, "GITHUB_REF": ref, "DISPATCH_EVIDENCE": str(evidence),
                   "GITHUB_EVENT_PATH": str(event_file), "GITHUB_RUN_ID": "20"}
            phases, aliases = [], []

            def guarded_phase(policy, phase, command, job_id, observed_summary):
                self.assertEqual(policy.name, f"{REPLAY_MODE}-policy.json")
                self.assertEqual(job_id, f"{REPLAY_MODE}-20-{phase}")
                self.assertEqual(observed_summary, summary)
                self.assertEqual(command[:3], [sys.executable, "-B", dispatch.__file__])
                phases.append((phase, command[3:]))
                if phase == "execution":
                    alias = Path(command[-1])
                    self.assertTrue(alias.is_dir())
                    aliases.append(alias)
                    output.mkdir()
                    (output / "manifest.json").write_text('{"eligible_final_verdict": false}')
                    raise RuntimeError("simulated capture failure")

            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch.platform, "system", return_value="Linux"),
                  patch.object(dispatch.platform, "machine", return_value="x86_64"),
                  patch.object(dispatch.platform, "freedesktop_os_release",
                               return_value={"ID": "ubuntu", "VERSION_ID": "22.04"}),
                  patch.object(dispatch, "git", side_effect=[
                      f"{self.head} {self.parent}", json.dumps(request), message,
                      f"A\t{dispatch.request_path(REPLAY_MODE)}"]),
                  patch.object(dispatch, "dispatch", side_effect=guarded_phase),
                  patch.object(dispatch, "read_run_history") as history):
                with self.assertRaisesRegex(RuntimeError, "simulated capture failure"):
                    dispatch.main()
                self.assertEqual(dict(os.environ), env)
            history.assert_called_once_with(ref.removeprefix("refs/heads/"), self.head, 20, summary)
            self.assertEqual(len(aliases), 1)
            self.assertEqual(phases, [
                ("inputs", ["hydrate", REPLAY_MODE, self.head, str(summary)]),
                ("install", ["install", REPLAY_MODE, str(tools), str(summary)]),
                ("execution", ["capture-replays", self.head, str(tools), str(summary),
                               str(output), str(aliases[0])]),
            ])
            self.assertFalse(aliases[0].exists())
            self.assertEqual((summary / "diagnostics/manifest.json").read_bytes(),
                             (output / "manifest.json").read_bytes())

    def test_replay_policy_and_execution_keep_existing_limits_and_shared_state(self):
        policy = dispatch.CONFIG / f"{REPLAY_MODE}-policy.json"
        existing = dispatch.CONFIG / "capture056-attempt06-policy.json"
        self.assertTrue(policy.is_file(), "Missing replay capture policy")
        self.assertEqual(policy.read_bytes(), existing.read_bytes())
        self.assertEqual(hashlib.sha256(policy.read_bytes()).hexdigest(),
                         "43e6b1478994a507a45138fdde36b5dc81ce26ce89f5456be7d2e0a7b6df8575")
        cli = [sys.executable, "-B", str(dispatch.VENDOR / "scripts/job_dispatch.py")]
        args = ["--workspace", str(dispatch.ROOT), "--policy", str(policy)]
        job = f"{REPLAY_MODE}-20-execution"
        command = ["mock-capture-replays"]
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory)

            def invoke(argv, stdout):
                stdout.write(b'{"status":"succeeded"}')
                return subprocess.CompletedProcess(argv, 0)

            with patch.object(dispatch.subprocess, "run", side_effect=invoke) as child:
                dispatch.dispatch(policy, "execution", command, job, summary)
                self.assertEqual([call.args[0] for call in child.call_args_list],
                                 [[*cli, "check", *args],
                                  [*cli, "run", *args, "--job-id", job, "--", *command]])
                receipt = (summary / "execution-status.json").read_bytes()
                with self.assertRaises(FileExistsError):
                    dispatch.dispatch(policy, "execution", command, job, summary)
                self.assertEqual(child.call_count, 2)
                self.assertEqual((summary / "execution-status.json").read_bytes(), receipt)

    def assert_mode_first_push_and_selector(self, mode, index):
        self.assertIn(mode, dispatch.MODES, "Missing hosted native mode")
        self.assertEqual(dispatch.MODES[index], mode)
        workflow = (dispatch.ROOT / ".github/workflows/mechanical-r2-dispatch.yml").read_text()
        branch = f"dispatch/mechanical-r2/{mode}"
        request = f"configs/dispatch/{mode}-request.json"
        self.assertIn(f"- {branch}", workflow)
        self.assertIn(f"- '{request}'", workflow)
        self.assertIn(f"github.ref_name == '{branch}'", workflow)
        self.assertIn(f"github.event.head_commit.message == 'Dispatch mechanical R2 {mode}'", workflow)
        self.assertIn(f"/mechanical-r2-dispatch/stage/{mode}/", workflow)
        env = {**self.env, "GITHUB_REF": f"refs/heads/{branch}"}
        message = f"Dispatch mechanical R2 {mode}"
        event = {**self.event, "head_commit": {"message": message}}
        self.assertEqual(dispatch.request_mode(env, event), mode)
        for invalid_env, invalid_event in (({**env, "GITHUB_RUN_ATTEMPT": "2"}, event),
                                           (env, {**event, "created": False})):
            with self.assertRaises(ValueError):
                dispatch.request_mode(invalid_env, invalid_event)

    def test_source_positive_mode_preserves_existing_routes_and_requires_first_push(self):
        self.assertEqual(dispatch.MODES[:9], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE,
        ))
        self.assert_mode_first_push_and_selector(SOURCE_POSITIVE_MODE, 9)
        self.assertEqual(dispatch.RUNNER_IMAGES[SOURCE_POSITIVE_MODE], "ubuntu-24.04")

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

    def history_visibility_fixture(self, bodies):
        clock = [0.0]
        positions = []

        def advance(seconds):
            self.assertGreater(seconds, 0)
            clock[0] += seconds

        def observe(request, *, timeout):
            self.assertEqual(request.get_method(), "GET")
            self.assertIsNone(request.get_header("Authorization"))
            self.assertGreater(timeout, 0)
            positions.append(clock[0])
            body = bodies[min(len(positions) - 1, len(bodies) - 1)]
            return io.BytesIO(body)

        self.enterContext(patch.object(dispatch, "HISTORY_VISIBILITY_TIMEOUT_SECONDS", 2, create=True))
        self.enterContext(patch.object(dispatch, "HISTORY_VISIBILITY_POLL_SECONDS", 1, create=True))
        self.enterContext(patch.object(dispatch.time, "monotonic", side_effect=lambda: clock[0]))
        self.enterContext(patch.object(dispatch.time, "sleep", side_effect=advance))
        self.enterContext(patch.object(dispatch.urllib.request, "urlopen", side_effect=observe))
        return positions

    def assert_history_observations(self, receipt, bodies, run_ids):
        observations = receipt["observations"]
        self.assertEqual(len(observations), len(bodies))
        from datetime import datetime
        times = []
        for item, body, ids in zip(observations, bodies, run_ids):
            timestamp = datetime.fromisoformat(item["observed_at"])
            self.assertIsNotNone(timestamp.utcoffset())
            times.append(timestamp)
            self.assertEqual(item["observed_run_ids"], ids)
            self.assertEqual(item["pages"], [{"number": 1,
                                              "sha256": hashlib.sha256(body).hexdigest()}])
        self.assertEqual(times, sorted(times))

    def test_capture065_history_accepts_current_first_row_after_empty_index_observation(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        empty = b'{"total_count":0,"workflow_runs":[]}'
        visible = json.dumps({"total_count": 1, "workflow_runs": [current]}).encode()
        positions = self.history_visibility_fixture([empty, visible])
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))

        dispatch.read_run_history(branch, self.head, 20, summary)

        self.assertEqual(positions, [0.0, 1.0])
        receipt = json.loads((summary / "workflow-history.json").read_text())
        self.assertEqual(receipt["status"], "accepted-first-push")
        self.assertEqual(receipt["observed_run_ids"], [20])
        self.assert_history_observations(receipt, [empty, visible], [[], [20]])

    def test_capture065_history_rejects_earlier_row_after_empty_index_observation(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        earlier = {**current, "id": 10, "head_sha": self.parent, "conclusion": "failure"}
        empty = b'{"total_count":0,"workflow_runs":[]}'
        visible = json.dumps({"total_count": 2, "workflow_runs": [current, earlier]}).encode()
        positions = self.history_visibility_fixture([empty, visible])
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))

        with self.assertRaisesRegex(RuntimeError, "eligible first push"):
            dispatch.read_run_history(branch, self.head, 20, summary)

        self.assertEqual(positions, [0.0, 1.0])
        receipt = json.loads((summary / "workflow-history.json").read_text())
        self.assertEqual(receipt["status"], "denied")
        self.assertIn("earlier push run", receipt["reason"])
        self.assert_history_observations(receipt, [empty, visible], [[], [20, 10]])

    def test_capture065_history_visibility_bound_denies_before_resource_phase(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        empty = b'{"total_count":0,"workflow_runs":[]}'
        positions = self.history_visibility_fixture([empty])
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        evidence = root / "evidence"
        event = root / "event.json"
        event.write_text(json.dumps(self.event))
        env = {**self.env, "GITHUB_REF": f"refs/heads/{branch}", "GITHUB_EVENT_PATH": str(event),
               "DISPATCH_EVIDENCE": str(evidence), "GITHUB_RUN_ID": "20"}
        mode = SOURCE_POSITIVE_REPLAY_MODE
        request = dict(schema_version=1, mode=mode, event="push", source_commit=self.parent)
        # Use the accepted attempt01 policy fixture to isolate the history/resource boundary.
        # The actual branch reaching read_run_history is the new immutable attempt02.
        with (patch.dict(os.environ, env, clear=True),
              patch.object(dispatch, "request_mode", return_value=mode),
              patch.object(dispatch.platform, "system", return_value="Linux"),
              patch.object(dispatch.platform, "machine", return_value="x86_64"),
              patch.object(dispatch.platform, "freedesktop_os_release",
                           return_value={"ID": "ubuntu", "VERSION_ID": "22.04"}),
              patch.object(dispatch, "git", side_effect=[
                  f"{self.head} {self.parent}", json.dumps(request), dispatch.marker_subject(mode),
                  f"A\t{dispatch.request_path(mode)}"]),
              patch.object(dispatch, "dispatch") as resource):
            with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                dispatch.main()
            resource.assert_not_called()
        self.assertEqual(positions, [0.0, 1.0])
        summary = evidence / "summary"
        receipt = json.loads((summary / "workflow-history.json").read_text())
        self.assertEqual(receipt["status"], "denied")
        self.assert_history_observations(receipt, [empty, empty], [[], []])
        index = json.loads((summary / "result-index.json").read_text())
        self.assertEqual(index["phase"], "workflow-history")
        self.assertFalse((evidence / "toolchain").exists())

    def test_capture065_history_denies_malformed_empty_container_without_polling(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        for container in ({}, ""):
            with self.subTest(container=container), tempfile.TemporaryDirectory() as directory:
                malformed = json.dumps({"total_count": 0, "workflow_runs": container}).encode()
                positions = self.history_visibility_fixture([malformed])
                summary = Path(directory)
                with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                    dispatch.read_run_history(branch, self.head, 20, summary)
                self.assertEqual(positions, [0.0])
                receipt = json.loads((summary / "workflow-history.json").read_text())
                self.assertEqual(receipt["status"], "denied")
                self.assert_history_observations(receipt, [malformed], [[]])

    def test_capture065_history_denies_exact_current_response_after_deadline(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        empty = b'{"total_count":0,"workflow_runs":[]}'
        visible = json.dumps({"total_count": 1, "workflow_runs": [current]}).encode()
        positions = self.history_visibility_fixture([empty, visible])
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        observe = dispatch.urllib.request.urlopen.side_effect
        elapsed_from_read = [0]
        monotonic = dispatch.time.monotonic.side_effect

        class DelayedResponse(io.BytesIO):
            def read(self, *args):
                elapsed_from_read[0] = 2
                return super().read(*args)

        def delayed_observation(*args, **kwargs):
            response = observe(*args, **kwargs)
            if len(positions) == 2:
                with response:
                    return DelayedResponse(response.read())
            return response

        with (patch.object(dispatch.time, "monotonic",
                           side_effect=lambda: monotonic() + elapsed_from_read[0]),
              patch.object(dispatch.urllib.request, "urlopen", side_effect=delayed_observation)):
            with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                dispatch.read_run_history(branch, self.head, 20, summary)
        self.assertEqual(positions, [0.0, 1.0])
        receipt = json.loads((summary / "workflow-history.json").read_text())
        self.assertEqual(receipt["status"], "denied")
        self.assertIn("deadline", receipt["reason"])
        observations = receipt["observations"]
        self.assertEqual(len(observations), 2)
        self.assert_history_observations(receipt, [empty, visible],
                                         [[], observations[1]["observed_run_ids"]])

    def test_capture065_history_denies_malformed_sha_on_later_row(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        for invalid_sha in (None, "g" * 40):
            with self.subTest(head_sha=invalid_sha), tempfile.TemporaryDirectory() as directory:
                later = {**current, "id": 30, "head_sha": invalid_sha}
                body = json.dumps({"total_count": 2, "workflow_runs": [later, current]}).encode()
                positions = self.history_visibility_fixture([body])
                summary = Path(directory)
                with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                    dispatch.read_run_history(branch, self.head, 20, summary)
                self.assertEqual(positions, [0.0])
                receipt = json.loads((summary / "workflow-history.json").read_text())
                self.assertEqual(receipt["status"], "denied")
                self.assert_history_observations(receipt, [body], [[]])

    def test_capture065_history_timeout_keeps_prior_empty_observation_decisions(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt02"
        empty = b'{"total_count":0,"workflow_runs":[]}'
        positions = self.history_visibility_fixture([empty])
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with self.assertRaisesRegex(RuntimeError, "eligible first push"):
            dispatch.read_run_history(branch, self.head, 20, summary)
        self.assertEqual(positions, [0.0, 1.0])
        receipt = json.loads((summary / "workflow-history.json").read_text())
        self.assertEqual(receipt["status"], "denied")
        self.assertEqual([item["status"] for item in receipt["observations"]],
                         ["waiting-valid-empty", "waiting-valid-empty"])

    def test_capture065_authenticated_history_uses_only_exact_self_workflow_get(self):
        from urllib.parse import parse_qs, urlsplit

        branch = "dispatch/mechanical-r2/capture-source065-attempt03"
        secret = "fixture-history-bearer"
        current = {"id": 20, "head_branch": branch, "head_sha": self.head, "event": "push"}
        body = json.dumps({"total_count": 1, "workflow_runs": [current]}).encode()
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        request_stub = Mock(return_value=io.BytesIO(body))
        with (patch.object(dispatch, "open_authenticated_history", request_stub, create=True),
              patch.object(dispatch.urllib.request, "urlopen") as legacy):
            dispatch.read_run_history(branch, self.head, 20, summary, token=secret)
        legacy.assert_not_called()
        request_stub.assert_called_once()
        request = request_stub.call_args.args[0]
        parts = urlsplit(request.full_url)
        self.assertEqual((parts.scheme, parts.netloc, parts.path),
                         ("https", "api.github.com",
                          "/repos/pwdel/autonomous-crawler-lab/actions/workflows/mechanical-r2-dispatch.yml/runs"))
        self.assertEqual(parse_qs(parts.query), {"branch": [branch], "event": ["push"],
                                                "page": ["1"], "per_page": ["50"]})
        self.assertEqual(request.get_method(), "GET")
        self.assertIsNone(request.data)
        self.assertEqual(request.get_header("Authorization"), f"Bearer {secret}")
        receipt = (summary / "workflow-history.json").read_text()
        self.assertNotIn(secret, receipt)
        self.assertEqual(json.loads(receipt)["status"], "accepted-first-push")

    def test_capture065_authenticated_history_never_follows_redirects(self):
        req = urllib.request.Request(dispatch.WORKFLOW_RUNS_API,
                                     headers={"Authorization": "Bearer fixture-history-bearer"})
        opener = Mock()
        with patch.object(dispatch.urllib.request, "build_opener", return_value=opener) as build:
            dispatch.open_authenticated_history(req, timeout=1)
        opener.open.assert_called_once_with(req, timeout=1)
        redirect, = [handler for handler in build.call_args.args
                     if isinstance(handler, urllib.request.HTTPRedirectHandler)]
        for target in ("https://unrelated.example/test", "https://api.github.com/rate_limit", "http://api.github.com/"):
            with self.subTest(target=target):
                self.assertIsNone(redirect.redirect_request(req, None, 302, "redirect", {}, target))

    def test_capture065_authenticated_transport_rejects_other_hosts_paths_and_methods(self):
        invalid = (
            urllib.request.Request("http://api.github.com/repos/pwdel/autonomous-crawler-lab/actions/workflows/mechanical-r2-dispatch.yml/runs"),
            urllib.request.Request("https://unrelated.example/"),
            urllib.request.Request("https://api.github.com/repos/other/project/actions/workflows/mechanical-r2-dispatch.yml/runs"),
            urllib.request.Request(dispatch.WORKFLOW_RUNS_API, method="POST"),
        )
        with patch.object(dispatch.urllib.request, "build_opener") as build:
            for request in invalid:
                with self.subTest(url=request.full_url), self.assertRaises(ValueError):
                    dispatch.open_authenticated_history(request, timeout=1)
        build.assert_not_called()

    def test_capture065_authenticated_history_denies_auth_http_errors_without_fallback(self):
        branch = "dispatch/mechanical-r2/capture-source065-attempt03"
        secret = "fixture-history-bearer"
        for status in (302, 401, 403, 429):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                summary = Path(directory)
                headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "123456789",
                           "Retry-After": f"malformed {secret}", "Set-Cookie": secret}
                error = urllib.error.HTTPError(dispatch.WORKFLOW_RUNS_API, status,
                                               secret, headers, io.BytesIO(secret.encode()))
                with (patch.object(dispatch, "open_authenticated_history",
                                   side_effect=error, create=True) as authenticated,
                      patch.object(dispatch.urllib.request, "urlopen") as legacy,
                      patch.object(dispatch.time, "sleep") as wait):
                    with self.assertRaisesRegex(RuntimeError, "eligible first push") as caught:
                        dispatch.read_run_history(branch, self.head, 20, summary, token=secret)
                authenticated.assert_called_once()
                legacy.assert_not_called()
                wait.assert_not_called()
                self.assertNotIn(secret, str(caught.exception))
                receipt = (summary / "workflow-history.json").read_text()
                self.assertNotIn(secret, receipt)
                self.assertNotIn("Set-Cookie", receipt)
                parsed = json.loads(receipt)
                self.assertEqual(parsed["http_status"], status)
                self.assertEqual(parsed["status"], "denied")

    def test_opt_in_history_missing_token_never_falls_back(self):
        for mode in (CAPTURE_AUTH_MODE, GNSS_AUTH_MODE):
            with self.subTest(mode=mode):
                self.assert_missing_history_token(mode)

    def assert_missing_history_token(self, mode):
        branch = f"dispatch/mechanical-r2/{mode}"
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with (patch.object(dispatch, "open_authenticated_history", create=True) as authenticated,
              patch.object(dispatch.urllib.request, "urlopen") as legacy,
              patch.object(dispatch.time, "sleep") as wait):
            with self.assertRaisesRegex(RuntimeError, "eligible first push"):
                dispatch.read_run_history(branch, self.head, 20, summary)
        authenticated.assert_not_called()
        legacy.assert_not_called()
        wait.assert_not_called()
        self.assertEqual(json.loads((summary / "workflow-history.json").read_text())["status"], "denied")

    def test_opt_in_routes_bind_exact_first_push_runner_policy_and_manifest(self):
        self.assert_mode_first_push_and_selector(CAPTURE_AUTH_MODE, 12)
        self.assert_mode_first_push_and_selector(GNSS_AUTH_MODE, 13)
        for mode, runner, old in (
                (CAPTURE_AUTH_MODE, "ubuntu-22.04", SOURCE_POSITIVE_REPLAY_SECOND_MODE),
                (GNSS_AUTH_MODE, "ubuntu-24.04", SOURCE_POSITIVE_MODE)):
            with self.subTest(mode=mode):
                self.assertEqual(dispatch.RUNNER_IMAGES[mode], runner)
                self.assertEqual((dispatch.CONFIG / f"{mode}-policy.json").read_bytes(),
                                 (dispatch.CONFIG / f"{old}-policy.json").read_bytes())
        original = dispatch.load_replay_manifest(SOURCE_POSITIVE_REPLAY_SECOND_MODE)
        candidate = dispatch.load_replay_manifest(CAPTURE_AUTH_MODE)
        for key in ("replays", "distinct_paths", "distinct_bytes", "mobile_overflow_only",
                    "desktop_viewport", "chromium_reference", "policy_reference"):
            self.assertEqual(candidate[key], original[key])

    def test_pcb8_relief_selects_exact_first_push_and_existing_native_policy(self):
        self.assertEqual(dispatch.MODES[:15], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE, GNSS_REPLAY_MODE,
        ))
        self.assert_mode_first_push_and_selector(PCB8_RELIEF_MODE, 15)
        self.assertEqual(dispatch.RUNNER_IMAGES[PCB8_RELIEF_MODE], "ubuntu-24.04")
        self.assertNotIn(PCB8_RELIEF_MODE, dispatch.REPLAY_MODES)
        policy = dispatch.CONFIG / f"{PCB8_RELIEF_MODE}-policy.json"
        old_policy = dispatch.CONFIG / f"{GNSS_AUTH_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(), old_policy.read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")

    def test_pcb8_relief_history_token_is_exactly_scoped_and_required(self):
        workflow = (dispatch.ROOT / ".github/workflows/mechanical-r2-dispatch.yml").read_text()
        token_line, = [line for line in workflow.splitlines() if "MECHANICAL_R2_HISTORY_TOKEN:" in line]
        expected = {CAPTURE_AUTH_MODE, GNSS_AUTH_MODE, GNSS_REPLAY_MODE,
                    PCB8_RELIEF_MODE, PCB8_REPLAY_MODE, PCB8_TOPOLOGY_MODE, PCB8_TOPOLOGY_REPLAY_MODE,
                    PCB8_LOCAL_TRIM_MODE, PCB8_LOCAL_TRIM_REPLAY_MODE}
        actual = {line.split("'")[1].rsplit("/", 1)[1] for line in token_line.split("github.ref ==")[1:]}
        self.assertEqual(actual, expected)
        self.assertIn("&& github.token || ''", token_line)
        self.assertIn("      actions: read", workflow)
        self.assertIn("          persist-credentials: false", workflow)
        self.assert_missing_history_token(PCB8_RELIEF_MODE)

    def test_pcb8_relief_main_uses_authenticated_history_and_three_guarded_phases(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(PCB8_RELIEF_MODE, "24.04", Path(directory))

    def test_pcb8_relief_inputs_bind_exact_archive_current_paths_and_receipt(self):
        pin_path = dispatch.CONFIG / f"{PCB8_RELIEF_MODE}-inputs.json"
        self.assertEqual(dispatch.PCB8_RELIEF_PINSET, pin_path)
        pin_digest = hashlib.sha256(pin_path.read_bytes()).hexdigest()
        self.assertEqual(dispatch.PCB8_RELIEF_PINSET_SHA256, pin_digest)
        pins = json.loads(pin_path.read_bytes())
        self.assertEqual(pins["mode"], PCB8_RELIEF_MODE)
        self.assertEqual(set(pins), {"schema_version", "mode", "frozen_hashes", "supplemental_current"})
        frozen, supplements = pins["frozen_hashes"], pins["supplemental_current"]
        self.assertEqual(len(frozen), 30)
        current = dict(supplements)
        for key, digest in frozen.items():
            revision, name = key.split(":", 1)
            if revision == dispatch.PRODUCER and (name.startswith("experiments/")
                                                  or name.endswith("/P126_3D.stp")):
                self.assertNotIn(name, current)
                current[name] = digest
        current.update({
            "experiments/mechanical_r2_material_plan.py":
                "f1ddf6091c9c19138405b55a44715271b1c17a869cba1839d506d2cad01b3e3f",
            "experiments/mechanical_r2_docking.py":
                "21f34b772f6856ce6ff0702e3ef495ef18b2655667562578e2146d9f614a0987",
        })
        self.assertEqual(len(current), 23 + len(supplements))
        self.assertEqual({name: dispatch.sha(dispatch.ROOT / name) for name in current}, current)
        manifest_path = pin_path.relative_to(dispatch.ROOT).as_posix()
        verify_cmd = (sys.executable, "-s", "-B", "-m", "experiments.mechanical_r2_pcb8_relief_probe",
                      "--verify-inputs-only", "--pinset-sha256", pin_digest,
                      "--source-commit", self.parent)

        for defect in (None, "parent", "frozen", "current"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as directory:
                summary = Path(directory)
                receipt = {"status": "inputs-verified", "mode": PCB8_RELIEF_MODE,
                           "head_commit": self.head, "source_commit": self.parent,
                           "pinset_sha256": pin_digest, "eligible_final_verdict": False,
                           "frozen_input_hashes": dict(frozen), "executing_source_hashes": dict(current)}
                if defect == "parent":
                    receipt["source_commit"] = "f" * 40
                elif defect in ("frozen", "current"):
                    field = "frozen_input_hashes" if defect == "frozen" else "executing_source_hashes"
                    receipt[field][next(iter(receipt[field]))] = "0" * 64

                def run_phase(*args, **kwargs):
                    if "--verify-inputs-only" in args:
                        self.assertEqual(args, verify_cmd)
                        self.assert_gnss_child_env(kwargs["env"])
                        kwargs["stdout"].write(json.dumps(receipt).encode())

                with (patch.dict(os.environ, self.gnss_child_env_fixture(), clear=True),
                      patch.object(dispatch, "run", side_effect=run_phase) as invoked,
                      patch.object(dispatch, "fetch_blob_paths") as blobs,
                      patch.object(dispatch.subprocess, "run") as sparse):
                    if defect is None:
                        dispatch.hydrate_pcb8_relief068(self.head, self.parent, summary)
                    else:
                        with self.assertRaises(ValueError):
                            dispatch.hydrate_pcb8_relief068(self.head, self.parent, summary)
                self.assertEqual([c.args for c in invoked.call_args_list if "--verify-inputs-only" in c.args],
                                 [verify_cmd])
                sparse.assert_called_once()
                self.assertEqual(sparse.call_args.args[0],
                                 ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
                self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                                 {*dispatch.BASE_PATHS, f"/{manifest_path}", *(f"/{p}" for p in current)})
                archived = {f"{rev}:{path}" for call in blobs.call_args_list
                            for rev, paths in [call.args] if rev != self.head for path in paths}
                self.assertEqual(archived, set(frozen))

    def test_pcb8_relief_install_uses_verified_native_runtime_and_clean_environment(self):
        self.assert_clean_native_install(PCB8_RELIEF_MODE)

    def test_pcb8_relief_native_timeout_is_240_seconds_and_keeps_partial_output(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        tools, summary, output = (root / name for name in ("tools", "summary", "output"))
        summary.mkdir()
        prefix, venv = tools / "Python/3.11.15/x64", tools / "venv"
        library = prefix / "lib/libpython3.11.so.1.0"
        python = venv / "bin/python"
        native = {"expected_prefix": str(prefix), "mapped_libpython": str(library)}
        expected = {"prefix": str(venv), "base_prefix": str(prefix),
                    "mapped_libpython": str(library), "pip": "fixture"}
        dispatch.json_write(summary / "toolchain.json", {"native_runtime": native, "venv": expected})
        dirty = self.gnss_child_env_fixture()
        observed = []
        raw = b"authentic completed-case fixture"

        def run_child(*args, **options):
            self.assert_gnss_child_env(options["env"])
            self.assertEqual(options["timeout"], 240)
            observed.append(args)
            output.mkdir()
            (output / "nominal-common.brep").write_bytes(raw)
            raise subprocess.TimeoutExpired(args, timeout=240)

        with (patch.dict(os.environ, dirty, clear=True),
              patch.object(dispatch, "loader_environment", side_effect=lambda _prefix, env: dict(env)),
              patch.object(dispatch, "runtime_identity", return_value=expected) as identity,
              patch.object(dispatch, "run", side_effect=run_child) as child):
            with self.assertRaises((RuntimeError, subprocess.TimeoutExpired)):
                dispatch.run_pcb8_relief_native(tools, summary, output, self.parent)
            child.assert_called_once()
            self.assertEqual(observed, [(str(python), "-s", "-B", "-m",
                                         "experiments.mechanical_r2_pcb8_relief_probe", "--output",
                                         str(output), "--pinset-sha256", dispatch.PCB8_RELIEF_PINSET_SHA256,
                                         "--source-commit", self.parent)])
            self.assert_gnss_child_env(identity.call_args.args[2])
            self.assertEqual((output / "nominal-common.brep").read_bytes(), raw)
            child.reset_mock()
            identity.return_value = {**expected, "mapped_libpython": "/wrong/libpython"}
            with self.assertRaisesRegex(RuntimeError, "Native runtime identity changed"):
                dispatch.run_pcb8_relief_native(tools, summary, root / "other-output", self.parent)
            child.assert_not_called()

    def test_pcb8_topology_keeps_existing_modes_and_requires_first_push_native_policy(self):
        self.assertEqual(dispatch.MODES[:17], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE, GNSS_REPLAY_MODE, PCB8_RELIEF_MODE, PCB8_REPLAY_MODE,
        ))
        mode = PCB8_TOPOLOGY_MODE
        self.assert_mode_first_push_and_selector(mode, 17)
        self.assertEqual(dispatch.PCB8_TOPOLOGY_MODE, mode)
        self.assertEqual(dispatch.RUNNER_IMAGES[mode], "ubuntu-24.04")
        self.assertNotIn(mode, dispatch.REPLAY_MODES)
        policy = dispatch.CONFIG / f"{mode}-policy.json"
        reference = dispatch.CONFIG / f"{PCB8_RELIEF_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(), reference.read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")

    def test_pcb8_topology_history_only_authentication_and_three_guarded_phases(self):
        self.assert_missing_history_token(PCB8_TOPOLOGY_MODE)
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(PCB8_TOPOLOGY_MODE, "24.04", Path(directory))

    def test_pcb8_topology_install_is_clean_verified_native_install(self):
        self.assertIn(PCB8_TOPOLOGY_MODE, dispatch.MODES)
        self.assert_clean_native_install(PCB8_TOPOLOGY_MODE)

    def test_pcb8_topology_hydrates_exact_head_and_checks_complete_preflight_receipts(self):
        mode = PCB8_TOPOLOGY_MODE
        self.assertIn(mode, dispatch.MODES)
        pin_path = dispatch.CONFIG / f"{mode}-inputs.json"
        self.assertEqual(dispatch.PCB8_TOPOLOGY_PINSET, pin_path)
        pin_digest = hashlib.sha256(pin_path.read_bytes()).hexdigest()
        self.assertEqual(dispatch.PCB8_TOPOLOGY_PINSET_SHA256, pin_digest)
        frozen_path = "research/evidence/mechanical-pcb8-topology-069/preregistration"
        scope = json.loads((dispatch.ROOT / frozen_path / "scope.json").read_text())
        frozen = scope["inputs"]["hashes"]
        members = {name: item["brep"]["sha256"] for name, item in
                   scope["inputs"]["member_inputs"].items()}
        additions = {f"{frozen_path}/{name}" for name in ("scope.json", "protocol-v2.json")}
        additions.update({"experiments/mechanical_r2_pcb8_topology_069.py",
                          "experiments/mechanical_r2_pcb8_topology_native_069.py",
                          "configs/mechanical-r2/cad-requirements-lock.txt"})
        self.assertEqual(len(frozen), 16)
        self.assertEqual(len(members), 2)
        self.assertFalse(set(frozen) & additions)
        current = {**frozen, **{p: dispatch.sha(dispatch.ROOT / p) for p in additions}}
        self.assertEqual(len(current), 21)
        self.assertEqual(json.loads(pin_path.read_bytes()),
                         {"schema_version": 1, "mode": mode, "executing_source_hashes": current})
        manifest_path = pin_path.relative_to(dispatch.ROOT).as_posix()
        verify_command = (sys.executable, "-s", "-B", "-m", "experiments.mechanical_r2_pcb8_topology_069",
                          "--verify-inputs-only", "--pinset-sha256", pin_digest,
                          "--source-commit", self.parent)
        dirty = self.gnss_child_env_fixture()
        for defect in (None, "status", "source_commit", "head_commit", "mode", "pinset_sha256",
                       "eligible_final_verdict", "executing_source_hashes", "archived_source_hashes",
                       "member_hashes"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as directory:
                summary = Path(directory)
                receipt = {"status": "inputs-verified", "mode": mode, "head_commit": self.head,
                           "source_commit": self.parent, "pinset_sha256": pin_digest,
                           "eligible_final_verdict": False, "executing_source_hashes": dict(current),
                           "archived_source_hashes": dict(frozen), "member_hashes": dict(members)}
                if defect and isinstance(receipt[defect], dict):
                    receipt[defect][next(iter(receipt[defect]))] = "0" * 64
                elif defect:
                    receipt[defect] = True if defect == "eligible_final_verdict" else "wrong"

                def run_phase(*args, **kwargs):
                    self.assertEqual(args, verify_command)
                    self.assert_gnss_child_env(kwargs["env"])
                    kwargs["stdout"].write(json.dumps(receipt).encode())

                with (patch.dict(os.environ, dirty, clear=True),
                      patch.object(dispatch, "run", side_effect=run_phase) as invoked,
                      patch.object(dispatch, "fetch_blob_paths") as blobs,
                      patch.object(dispatch.subprocess, "run") as sparse):
                    if defect is None:
                        dispatch.hydrate_pcb8_topology069(self.head, self.parent, summary)
                    else:
                        with self.assertRaises(ValueError):
                            dispatch.hydrate_pcb8_topology069(self.head, self.parent, summary)
                invoked.assert_called_once()
                blobs.assert_called_once()
                head, paths = blobs.call_args.args
                self.assertEqual(head, self.head)
                self.assertCountEqual(paths, [*current, manifest_path])
                sparse.assert_called_once()
                self.assertEqual(sparse.call_args.args[0],
                                 ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
                self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                                 {*dispatch.BASE_PATHS, f"/{manifest_path}", *(f"/{p}" for p in current)})
                self.assertEqual((summary / "input-verification.json").read_bytes(),
                                 json.dumps(receipt).encode())

        with tempfile.TemporaryDirectory() as directory:
            malformed = Path(directory) / "unreviewed.json"
            malformed.write_bytes(pin_path.read_bytes() + b" ")
            with (patch.object(dispatch, "PCB8_TOPOLOGY_PINSET", malformed),
                  patch.object(dispatch, "fetch_blob_paths") as blobs, patch.object(dispatch, "run") as run):
                with self.assertRaises(ValueError):
                    dispatch.hydrate_pcb8_topology069(self.head, self.parent, Path(directory))
                blobs.assert_not_called()
                run.assert_not_called()

    def test_pcb8_topology_native_timeout_is_240_seconds_and_keeps_partial_output(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        tools, summary, output = (root / name for name in ("tools", "summary", "output"))
        summary.mkdir()
        prefix, venv = tools / "Python/3.11.15/x64", tools / "venv"
        library = prefix / "lib/libpython3.11.so.1.0"
        python = venv / "bin/python"
        native = {"expected_prefix": str(prefix), "mapped_libpython": str(library)}
        expected = {"prefix": str(venv), "base_prefix": str(prefix),
                    "mapped_libpython": str(library), "pip": "fixture"}
        dispatch.json_write(summary / "toolchain.json", {"native_runtime": native, "venv": expected})
        dirty = self.gnss_child_env_fixture()
        observed = []
        raw = b"authentic completed-case fixture"

        def run_child(*args, **options):
            self.assert_gnss_child_env(options["env"])
            self.assertEqual(options["timeout"], 240)
            observed.append(args)
            output.mkdir()
            (output / "retained-band.brep").write_bytes(raw)
            raise subprocess.TimeoutExpired(args, timeout=240)

        with (patch.dict(os.environ, dirty, clear=True),
              patch.object(dispatch, "loader_environment", side_effect=lambda _prefix, env: dict(env)),
              patch.object(dispatch, "runtime_identity", return_value=expected) as identity,
              patch.object(dispatch, "run", side_effect=run_child) as child):
            with self.assertRaises((RuntimeError, subprocess.TimeoutExpired)):
                dispatch.run_pcb8_topology_native(tools, summary, output, self.parent)
            child.assert_called_once()
            self.assertEqual(observed, [(str(python), "-s", "-B", "-m",
                                         "experiments.mechanical_r2_pcb8_topology_069", "--output",
                                         str(output), "--pinset-sha256", dispatch.PCB8_TOPOLOGY_PINSET_SHA256,
                                         "--source-commit", self.parent)])
            self.assert_gnss_child_env(identity.call_args.args[2])
            self.assertEqual((output / "retained-band.brep").read_bytes(), raw)
            child.reset_mock()
            identity.return_value = {**expected, "mapped_libpython": "/wrong/libpython"}
            with self.assertRaisesRegex(RuntimeError, "Native runtime identity changed"):
                dispatch.run_pcb8_topology_native(tools, summary, root / "other-output", self.parent)
            child.assert_not_called()
        dispatch.summarize(output, summary, {"status": "failed"}, copy_diagnostics=True)
        index = json.loads((summary / "result-index.json").read_text())
        self.assertEqual(index["files"], [{"path": "retained-band.brep", "bytes": len(raw),
                                           "sha256": hashlib.sha256(raw).hexdigest()}])

    def test_pcb8_local_trim_keeps_existing_modes_and_requires_first_push_native_policy(self):
        self.assertEqual(dispatch.MODES[:19], (
            "interface057-probe02", "capture056-attempt06", CONTROLS_MODE, STATE_MODE,
            OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE, REPLAY_MODE, SOURCE_POSITIVE_MODE,
            SOURCE_POSITIVE_REPLAY_MODE, SOURCE_POSITIVE_REPLAY_SECOND_MODE, CAPTURE_AUTH_MODE,
            GNSS_AUTH_MODE, GNSS_REPLAY_MODE, PCB8_RELIEF_MODE, PCB8_REPLAY_MODE,
            PCB8_TOPOLOGY_MODE, PCB8_TOPOLOGY_REPLAY_MODE,
        ))
        mode = PCB8_LOCAL_TRIM_MODE
        self.assert_mode_first_push_and_selector(mode, 19)
        self.assertEqual(dispatch.PCB8_LOCAL_TRIM_MODE, mode)
        self.assertEqual(dispatch.RUNNER_IMAGES[mode], "ubuntu-24.04")
        self.assertNotIn(mode, dispatch.REPLAY_MODES)
        policy = dispatch.CONFIG / f"{mode}-policy.json"
        reference = dispatch.CONFIG / f"{PCB8_TOPOLOGY_MODE}-policy.json"
        self.assertEqual(policy.read_bytes(), reference.read_bytes())
        self.assertEqual(dispatch.sha(policy),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")

    def test_pcb8_local_trim_history_only_authentication_and_three_guarded_phases(self):
        self.assert_missing_history_token(PCB8_LOCAL_TRIM_MODE)
        with tempfile.TemporaryDirectory() as directory:
            self.assert_opt_in_main(PCB8_LOCAL_TRIM_MODE, "24.04", Path(directory))

    def test_pcb8_local_trim_install_is_clean_verified_native_install(self):
        self.assertIn(PCB8_LOCAL_TRIM_MODE, dispatch.MODES)
        self.assert_clean_native_install(PCB8_LOCAL_TRIM_MODE)

    def test_pcb8_local_trim_hydrates_exact_head_and_checks_complete_preflight_receipts(self):
        mode = PCB8_LOCAL_TRIM_MODE
        self.assertIn(mode, dispatch.MODES)
        pin_path = dispatch.CONFIG / f"{mode}-inputs.json"
        self.assertEqual(dispatch.PCB8_LOCAL_TRIM_PINSET, pin_path)
        pin_digest = hashlib.sha256(pin_path.read_bytes()).hexdigest()
        self.assertEqual(dispatch.PCB8_LOCAL_TRIM_PINSET_SHA256, pin_digest)
        frozen_path = "research/evidence/mechanical-pcb8-local-trim-070/preregistration"
        self.assertEqual(pin_digest, "1a9bfba15cd7269491c02976fd23c8dad7ed9d426321217209da620faea5d40a")
        protocol = json.loads((dispatch.ROOT / frozen_path / "protocol-v3.json").read_text())
        prior = protocol["comparison_069"]
        frozen = prior["closure"]
        basename = Path(prior["input_member"]).name
        archive_path = f"research/evidence/mechanical-pcb8-topology-069/attempt01/{basename}"
        members = {basename: frozen[archive_path]}
        additions = {f"{frozen_path}/{name}" for name in ("scope-v3.json", "protocol-v3.json")}
        additions.update({"experiments/mechanical_r2_pcb8_local_trim_070.py",
                          "experiments/mechanical_r2_pcb8_local_trim_native_070.py"})
        self.assertEqual(len(frozen), 17)
        self.assertEqual(len(members), 1)
        self.assertFalse(set(frozen) & additions)
        current = {**frozen, **{p: dispatch.sha(dispatch.ROOT / p) for p in additions}}
        self.assertEqual(len(current), 21)
        self.assertEqual(json.loads(pin_path.read_bytes()),
                         {"schema_version": 1, "mode": mode, "executing_source_hashes": current})
        manifest_path = pin_path.relative_to(dispatch.ROOT).as_posix()
        verify_command = (sys.executable, "-s", "-B", "-m", "experiments.mechanical_r2_pcb8_local_trim_070",
                          "--verify-inputs-only", "--pinset-sha256", pin_digest,
                          "--source-commit", self.parent)
        dirty = self.gnss_child_env_fixture()
        for defect in (None, "status", "source_commit", "head_commit", "mode", "pinset_sha256",
                       "eligible_final_verdict", "executing_source_hashes", "archived_source_hashes",
                       "member_hashes", "comparison_069", "comparison_run", "comparison_marker",
                       "comparison_source", "scope_sha256", "protocol_sha256"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as directory:
                summary = Path(directory)
                receipt = {"status": "inputs-verified", "mode": mode, "head_commit": self.head,
                           "source_commit": self.parent, "pinset_sha256": pin_digest,
                           "eligible_final_verdict": False, "executing_source_hashes": dict(current),
                           "archived_source_hashes": dict(frozen), "member_hashes": dict(members),
                           "comparison_069": [str(prior["run"]), prior["marker"], prior["source"]],
                           "scope_sha256": current[f"{frozen_path}/scope-v3.json"],
                           "protocol_sha256": current[f"{frozen_path}/protocol-v3.json"]}
                if defect in ("comparison_run", "comparison_marker", "comparison_source"):
                    index = ("comparison_run", "comparison_marker", "comparison_source").index(defect)
                    receipt["comparison_069"][index] = ("47899067763", "0" * 40, "1" * 40)[index]
                elif defect and isinstance(receipt[defect], dict):
                    receipt[defect][next(iter(receipt[defect]))] = "0" * 64
                elif defect:
                    receipt[defect] = True if defect == "eligible_final_verdict" else "wrong"

                def run_phase(*args, **kwargs):
                    self.assertEqual(args, verify_command)
                    self.assert_gnss_child_env(kwargs["env"])
                    kwargs["stdout"].write(json.dumps(receipt).encode())

                with (patch.dict(os.environ, dirty, clear=True),
                      patch.object(dispatch, "run", side_effect=run_phase) as invoked,
                      patch.object(dispatch, "fetch_blob_paths") as blobs,
                      patch.object(dispatch.subprocess, "run") as sparse):
                    if defect is None:
                        dispatch.hydrate_pcb8_local_trim070(self.head, self.parent, summary)
                    else:
                        with self.assertRaises(ValueError):
                            dispatch.hydrate_pcb8_local_trim070(self.head, self.parent, summary)
                invoked.assert_called_once()
                blobs.assert_called_once()
                head, paths = blobs.call_args.args
                self.assertEqual(head, self.head)
                self.assertCountEqual(paths, [*current, manifest_path])
                sparse.assert_called_once()
                self.assertEqual(sparse.call_args.args[0],
                                 ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
                self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                                 {*dispatch.BASE_PATHS, f"/{manifest_path}", *(f"/{p}" for p in current)})
                self.assertEqual((summary / "input-verification.json").read_bytes(),
                                 json.dumps(receipt).encode())

        with tempfile.TemporaryDirectory() as directory:
            malformed = Path(directory) / "unreviewed.json"
            malformed.write_bytes(pin_path.read_bytes() + b" ")
            with (patch.object(dispatch, "PCB8_LOCAL_TRIM_PINSET", malformed),
                  patch.object(dispatch, "fetch_blob_paths") as blobs, patch.object(dispatch, "run") as run):
                with self.assertRaises(ValueError):
                    dispatch.hydrate_pcb8_local_trim070(self.head, self.parent, Path(directory))
                blobs.assert_not_called()
                run.assert_not_called()

    def test_pcb8_local_trim_native_timeout_is_240_seconds_and_keeps_partial_output(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        tools, summary, output = (root / name for name in ("tools", "summary", "output"))
        summary.mkdir()
        prefix, venv = tools / "Python/3.11.15/x64", tools / "venv"
        library = prefix / "lib/libpython3.11.so.1.0"
        python = venv / "bin/python"
        native = {"expected_prefix": str(prefix), "mapped_libpython": str(library)}
        expected = {"prefix": str(venv), "base_prefix": str(prefix),
                    "mapped_libpython": str(library), "pip": "fixture"}
        dispatch.json_write(summary / "toolchain.json", {"native_runtime": native, "venv": expected})
        dirty = self.gnss_child_env_fixture()
        observed = []
        raw = b"authentic completed-case fixture"

        def run_child(*args, **options):
            self.assert_gnss_child_env(options["env"])
            self.assertEqual(options["timeout"], 240)
            observed.append(args)
            output.mkdir()
            (output / "retained-band.brep").write_bytes(raw)
            raise subprocess.TimeoutExpired(args, timeout=240)

        with (patch.dict(os.environ, dirty, clear=True),
              patch.object(dispatch, "loader_environment", side_effect=lambda _prefix, env: dict(env)),
              patch.object(dispatch, "runtime_identity", return_value=expected) as identity,
              patch.object(dispatch, "run", side_effect=run_child) as child):
            with self.assertRaises((RuntimeError, subprocess.TimeoutExpired)):
                dispatch.run_pcb8_local_trim_native(tools, summary, output, self.parent)
            child.assert_called_once()
            self.assertEqual(observed, [(str(python), "-s", "-B", "-m",
                                         "experiments.mechanical_r2_pcb8_local_trim_070", "--out",
                                         str(output), "--pinset-sha256", dispatch.PCB8_LOCAL_TRIM_PINSET_SHA256,
                                         "--source-commit", self.parent)])
            self.assert_gnss_child_env(identity.call_args.args[2])
            self.assertEqual((output / "retained-band.brep").read_bytes(), raw)
            child.reset_mock()
            identity.return_value = {**expected, "mapped_libpython": "/wrong/libpython"}
            with self.assertRaisesRegex(RuntimeError, "Native runtime identity changed"):
                dispatch.run_pcb8_local_trim_native(tools, summary, root / "other-output", self.parent)
            child.assert_not_called()
        dispatch.summarize(output, summary, {"status": "failed"}, copy_diagnostics=True)
        index = json.loads((summary / "result-index.json").read_text())
        self.assertEqual(index["files"], [{"path": "retained-band.brep", "bytes": len(raw),
                                           "sha256": hashlib.sha256(raw).hexdigest()}])

    def test_gnss_route_pins_checked_in_successor_manifest(self):
        pin_path = dispatch.CONFIG / f"{GNSS_AUTH_MODE}-inputs.json"
        self.assertEqual(dispatch.GNSS_PINSET, pin_path)
        self.assertEqual(dispatch.GNSS_PINSET_SHA256, hashlib.sha256(pin_path.read_bytes()).hexdigest())
        pins = json.loads(pin_path.read_bytes())
        self.assertEqual(pins["mode"], GNSS_AUTH_MODE)
        self.assertEqual(len(pins["frozen_hashes"]), 30)
        self.assertEqual(len(pins["supplemental_current"]), 5)

    def test_gnss_inputs_use_exact_sparse_projection_and_successor_verifier(self):
        pins = json.loads(dispatch.GNSS_PINSET.read_bytes())
        frozen = pins["frozen_hashes"]
        current = set(pins["supplemental_current"])
        for key in frozen:
            revision, name = key.split(":", 1)
            if revision == dispatch.PRODUCER and (name.startswith("experiments/")
                                                  or name.endswith("/P126_3D.stp")):
                current.add(name)
        self.assertEqual(len(current), 28)
        manifest_path = dispatch.GNSS_PINSET.relative_to(dispatch.ROOT).as_posix()
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        verify_cmd = (sys.executable, "-s", "-B", "-m", "experiments.mechanical_r2_gnss_finish_probe",
                      "--verify-inputs-only", "--pinset-sha256", dispatch.GNSS_PINSET_SHA256,
                      "--source-commit", self.parent)

        def run_phase(*args, **options):
            if "--verify-inputs-only" in args:
                self.assertEqual(args, verify_cmd)
                self.assert_gnss_child_env(options["env"])
                options["stdout"].write(json.dumps({
                    "status": "inputs-verified", "mode": GNSS_AUTH_MODE,
                    "head_commit": self.head, "source_commit": self.parent,
                    "pinset_sha256": dispatch.GNSS_PINSET_SHA256, "eligible_final_verdict": False,
                    "frozen_input_hashes": frozen,
                    "executing_source_hashes": {name: dispatch.sha(dispatch.ROOT / name)
                                                for name in sorted(current)},
                }).encode())

        with (patch.dict(os.environ, self.gnss_child_env_fixture(), clear=True),
              patch.object(dispatch, "run", side_effect=run_phase) as invoked,
              patch.object(dispatch, "fetch_blob_paths") as blobs,
              patch.object(dispatch.subprocess, "run") as sparse):
            dispatch.hydrate_gnss067(self.head, self.parent, summary)

        self.assertEqual([c.args for c in invoked.call_args_list if "--verify-inputs-only" in c.args],
                         [verify_cmd])
        sparse.assert_called_once()
        self.assertEqual(sparse.call_args.args[0],
                         ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
        self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                         {*dispatch.BASE_PATHS, f"/{manifest_path}", *(f"/{path}" for path in current)})
        archived = {f"{rev}:{path}" for call in blobs.call_args_list
                    for rev, paths in [call.args] if rev != self.head for path in paths}
        self.assertEqual(archived, set(frozen))

    @staticmethod
    def gnss_child_env_fixture():
        return {key: "fixture-alternate-environment" for key in (
            "MECHANICAL_R2_HISTORY_TOKEN", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP",
            "PYTHONUSERBASE", "PYTHONPYCACHEPREFIX", "PYTHONSAFEPATH",
        )}

    def assert_gnss_child_env(self, env):
        for key in self.gnss_child_env_fixture():
            self.assertNotIn(key, env)
        self.assertEqual(env["PYTHONNOUSERSITE"], "1")
        self.assertEqual(env["PYTHONDONTWRITEBYTECODE"], "1")

    def test_gnss_install_uses_native_runtime_and_cleans_every_child_environment(self):
        self.assert_clean_native_install(GNSS_AUTH_MODE)

    def assert_clean_native_install(self, mode):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        tools, summary = root / "tools", root / "summary"
        summary.mkdir()
        prefix, venv = tools / "Python/3.11.15/x64", tools / "venv"
        library = prefix / "lib/libpython3.11.so.1.0"
        runtime, python = prefix / "bin/python", venv / "bin/python"
        native = {"expected_prefix": str(prefix), "mapped_libpython": str(library)}
        dirty = self.gnss_child_env_fixture()

        def native_python(env, actual_tools, actual_summary):
            self.assert_gnss_child_env(env)
            self.assertEqual((actual_tools, actual_summary), (tools, summary))
            return runtime, native

        def scoped_loader(actual_prefix, env):
            self.assertEqual(actual_prefix, prefix)
            self.assert_gnss_child_env(env)
            return {**env, "LD_LIBRARY_PATH": str(library.parent)}

        with (patch.dict(os.environ, dirty, clear=True),
              patch.object(dispatch, "native_python", side_effect=native_python) as select,
              patch.object(dispatch, "loader_environment", side_effect=scoped_loader) as loader,
              patch.object(dispatch, "runtime_identity", return_value={"pip": "fixture"}) as identify,
              patch.object(dispatch, "run") as child,
              patch.object(dispatch.urllib.request, "urlopen",
                           side_effect=AssertionError("Unexpected browser installation")) as browser):
            dispatch.install(mode, tools, summary)
            self.assertEqual(dict(os.environ), dirty)

        select.assert_called_once()
        loader.assert_called_once()
        identify.assert_called_once()
        browser.assert_not_called()
        args, kwargs = identify.call_args
        self.assertEqual(args[:2], (python, prefix))
        self.assertEqual(kwargs, {"venv": venv})
        self.assert_gnss_child_env(args[2])
        self.assertEqual(args[2]["LD_LIBRARY_PATH"], str(library.parent))
        self.assertEqual([call.args for call in child.call_args_list], [
            (runtime, "-I", "-m", "venv", str(venv)),
            (str(python), "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
             "--only-binary=:all:", "--no-deps", "-r", str(dispatch.ROOT / dispatch.CAD_LOCK)),
            (str(python), "-m", "pip", "check"),
            (str(python), "-B", dispatch.__file__, "verify-python",
             str(dispatch.ROOT / dispatch.CAD_LOCK), str(summary), str(venv)),
        ])
        for call in child.call_args_list:
            self.assertEqual(call.kwargs["env"], args[2])
        self.assertEqual(json.loads((summary / "native-python.json").read_text()),
                         {"executable": str(runtime), **native})

    def test_gnss_native_route_scrubs_environment_and_rechecks_verified_venv(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        tools, summary, output = (root / name for name in ("tools", "summary", "output"))
        summary.mkdir()
        prefix, venv = tools / "Python/3.11.15/x64", tools / "venv"
        library = prefix / "lib/libpython3.11.so.1.0"
        python = venv / "bin/python"
        native = {"expected_prefix": str(prefix), "mapped_libpython": str(library)}
        expected = {"prefix": str(venv), "base_prefix": str(prefix),
                    "mapped_libpython": str(library), "pip": "fixture"}
        dispatch.json_write(summary / "toolchain.json", {"native_runtime": native, "venv": expected})
        parent_env = self.gnss_child_env_fixture()
        with (patch.dict(os.environ, parent_env, clear=True),
              patch.object(dispatch, "loader_environment",
                           side_effect=lambda _prefix, env: {**env, "LD_LIBRARY_PATH": str(library.parent)}) as loader,
              patch.object(dispatch, "runtime_identity", return_value=expected) as identity,
              patch.object(dispatch, "run") as child):
            dispatch.run_gnss_finish_native(tools, summary, output, self.parent)
            loader.assert_called_once()
            self.assertEqual(loader.call_args.args[0], prefix)
            identity.assert_called_once()
            args, options = identity.call_args
            self.assertEqual(args[:2], (python, prefix))
            self.assertEqual(options["venv"], venv)
            self.assert_gnss_child_env(args[2])
            child.assert_called_once_with(
                str(python), "-s", "-B", "-m", "experiments.mechanical_r2_gnss_finish_probe",
                "--output", str(output), "--pinset-sha256", dispatch.GNSS_PINSET_SHA256,
                "--source-commit", self.parent, env=args[2])
            self.assertEqual(args[2]["LD_LIBRARY_PATH"], str(library.parent))
            self.assertEqual(dict(os.environ), parent_env)

            child.reset_mock()
            identity.return_value = {**expected, "mapped_libpython": "/wrong/libpython"}
            with self.assertRaisesRegex(RuntimeError, "Native runtime identity changed"):
                dispatch.run_gnss_finish_native(tools, summary, output, self.parent)
            child.assert_not_called()

    def test_authenticated_history_redacts_opener_value_error_without_fallback(self):
        summary = Path(self.enterContext(tempfile.TemporaryDirectory()))
        secret = "fixture-history-bearer"
        branch = f"dispatch/mechanical-r2/{CAPTURE_AUTH_MODE}"
        with (patch.object(dispatch, "open_authenticated_history", create=True,
                           side_effect=ValueError(f"transport detail {secret}")) as authenticated,
              patch.object(dispatch.urllib.request, "urlopen") as anonymous,
              patch.object(dispatch.time, "sleep") as sleep):
            with self.assertRaisesRegex(RuntimeError, "eligible first push") as caught:
                dispatch.read_run_history(branch, self.head, 20, summary, token=secret)
        authenticated.assert_called_once()
        anonymous.assert_not_called()
        sleep.assert_not_called()
        self.assertNotIn(secret, str(caught.exception))
        self.assertTrue(caught.exception.__suppress_context__)
        receipt = (summary / "workflow-history.json").read_text()
        self.assertNotIn(secret, receipt)
        self.assertNotIn("transport detail", receipt)
        self.assertEqual(json.loads(receipt)["status"], "denied")

    def test_opt_in_main_hands_token_only_to_history_and_keeps_three_phases(self):
        for mode, version in ((CAPTURE_AUTH_MODE, "22.04"), (GNSS_AUTH_MODE, "24.04")):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                self.assert_opt_in_main(mode, version, Path(directory))

    def assert_opt_in_main(self, mode, version, root):
        var = "MECHANICAL_R2_HISTORY_TOKEN"
        secret = "fixture-history-bearer"
        branch = f"dispatch/mechanical-r2/{mode}"
        evidence, event_path = root / "evidence", root / "event.json"
        event = {**self.event, "head_commit": {"message": dispatch.marker_subject(mode)}}
        event_path.write_text(json.dumps(event))
        request = dict(schema_version=1, mode=mode, event="push", source_commit=self.parent)
        git_replies = iter((f"{self.head} {self.parent}", json.dumps(request),
                            dispatch.marker_subject(mode), f"A\t{dispatch.request_path(mode)}"))
        phases = []

        def fake_git(*unused):
            self.assertNotIn(var, os.environ)
            return next(git_replies)

        def history(observed_branch, head, run_id, summary, *, token):
            self.assertNotIn(var, os.environ)
            self.assertEqual((observed_branch, head, run_id, token), (branch, self.head, 20, secret))

        def phase(_policy, phase_name, command, _job, _summary):
            self.assertNotIn(var, os.environ)
            self.assertNotIn(secret, command)
            phases.append((phase_name, command[3:]))

        env = {**self.env, var: secret, "GITHUB_REF": f"refs/heads/{branch}",
               "GITHUB_EVENT_PATH": str(event_path), "DISPATCH_EVIDENCE": str(evidence),
               "GITHUB_RUN_ID": "20"}
        with (patch.dict(os.environ, env, clear=True),
              patch.object(dispatch.platform, "system", return_value="Linux"),
              patch.object(dispatch.platform, "machine", return_value="x86_64"),
              patch.object(dispatch.platform, "freedesktop_os_release",
                           return_value={"ID": "ubuntu", "VERSION_ID": version}),
              patch.object(dispatch, "git", side_effect=fake_git),
              patch.object(dispatch, "read_run_history", side_effect=history) as history_mock,
              patch.object(dispatch, "dispatch", side_effect=phase)):
            dispatch.main()
        history_mock.assert_called_once()
        self.assertEqual([phase for phase, _ in phases], ["inputs", "install", "execution"])
        summary, tools, output = map(str, (evidence / "summary", evidence / "toolchain",
                                          evidence / "stage" / mode))
        self.assertEqual(phases[1][1], ["install", mode, tools, summary])
        if mode == PCB8_RELIEF_MODE:
            self.assertEqual(phases[0][1], ["hydrate-pcb8-relief068", self.head, self.parent, summary])
            self.assertEqual(phases[2][1], ["run-pcb8-relief-native", tools, summary, output, self.parent])
        elif mode == PCB8_TOPOLOGY_MODE:
            self.assertEqual(phases[0][1], ["hydrate-pcb8-topology069", self.head, self.parent, summary])
            self.assertEqual(phases[2][1], ["run-pcb8-topology-native", tools, summary, output, self.parent])
        elif mode == PCB8_LOCAL_TRIM_MODE:
            self.assertEqual(phases[0][1], ["hydrate-pcb8-local-trim070", self.head, self.parent, summary])
            self.assertEqual(phases[2][1], ["run-pcb8-local-trim-native", tools, summary, output, self.parent])
        elif mode == GNSS_AUTH_MODE:
            self.assertEqual(phases[0][1], ["hydrate-gnss067", self.head, self.parent, summary])
            self.assertEqual(phases[2][1], ["run-gnss-finish-native", tools, summary, output, self.parent])
        else:
            self.assertEqual(phases[0][1], ["hydrate", mode, self.head, summary])
            self.assertEqual(phases[2][1][:-1], ["capture-replays", self.head, tools, summary, output])
            self.assertFalse(Path(phases[2][1][-1]).exists())
        for receipt in (evidence / "summary").glob("*.json"):
            self.assertNotIn(secret, receipt.read_text())

    def test_bootstrap_shields_fake_interpreter_probes_from_history_token(self):
        selector = dispatch.HERE / "select_hosted_python.sh"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            probe_log = root / "seen"
            candidate = root / "fake-python"
            candidate.write_text(
                '#!/bin/sh\n'
                'if [ "$1" = "-I" ]; then\n'
                '  [ -z "${MECHANICAL_R2_HISTORY_TOKEN+x}" ] || exit 20\n'
                '  printf "probe\\n" >> "$PROBE_LOG"\n'
                'else\n'
                '  [ "$1" = "-B" ] && [ "$2" = "-E" ] && [ "$3" = "-s" ] && [ "$MECHANICAL_R2_HISTORY_TOKEN" = "test-only" ] || exit 21\n'
                '  printf "final\\n" >> "$PROBE_LOG"\n'
                'fi\n')
            candidate.chmod(0o700)
            command = ["bash", "-c", 'source "$1"; shift; run_hosted_python "$@"',
                       "test", str(selector), str(candidate)]
            subprocess.run(command, check=True, capture_output=True,
                           env={**os.environ, "MECHANICAL_R2_HISTORY_TOKEN": "test-only",
                                "PROBE_LOG": str(probe_log)})
            self.assertEqual(probe_log.read_text().splitlines(), ["probe", "final"])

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

    def test_source_hydration_preserves_frozen_receipt_and_hashes_current_inputs(self):
        self.assert_frozen_and_current_hydration(SOURCE_MODE, SOURCE_INPUTS)

    def test_pair_local_hydration_binds_only_current_frozen_and_archived_inputs(self):
        self.assert_frozen_and_current_hydration(PAIR_LOCAL_MODE, PAIR_LOCAL_INPUTS,
                                                ARCHIVED_GLOBAL_HASHES)

    def test_pair_local_hydration_rejects_modified_archived_global_result(self):
        self.assert_frozen_and_current_hydration(PAIR_LOCAL_MODE, PAIR_LOCAL_INPUTS,
                                                ARCHIVED_GLOBAL_HASHES, tamper_archive=True)

    def test_corpus_hydration_preserves_frozen_and_ten_current_inputs_without_archived_query(self):
        self.assert_frozen_and_current_hydration(CORPUS_MODE, CORPUS_INPUTS)

    def test_source_positive_hydration_requires_eleven_current_and_thirty_frozen_inputs(self):
        self.assertEqual(len(SOURCE_POSITIVE_INPUTS), 11)
        self.assert_frozen_and_current_hydration(SOURCE_POSITIVE_MODE, SOURCE_POSITIVE_INPUTS)

    def assert_frozen_and_current_hydration(self, mode, inputs, archived=None,
                                            *, tamper_archive=False):
        self.assertIn(mode, dispatch.MODES, "Missing frozen-source native route")
        archived = archived or {}
        producer_paths = [f"experiments/frozen_{i:02}.py" for i in range(22)]
        ignored = "fixtures/not-an-experiment.step"
        fixture = json.dumps({"inputs": [{"path": path}
                                         for path in [*producer_paths, ignored]]}).encode()
        packet_paths = [f"{dispatch.PACKET_DIR}/{name}" for name in (
            "runtime.json", "native-properties.json", "design.json", "cases/nominal-selected.json",
            "assembly.step.gz", "units/roof.step.gz")]
        supplier = "configs/solar/source-cad/P126_3D.stp"
        freeze = "configs/mechanical-r2/system-placement-056-freeze.json"
        frozen = {path: hashlib.sha256(path.encode()).hexdigest()
                  for path in [*producer_paths, freeze, supplier, *packet_paths]}
        receipt = {"hashes": frozen, "eligible_final_verdict": False}
        verify_cmd = (sys.executable, "-B", "-m", "experiments.mechanical_r2_interface_probe",
                      "--verify-inputs-only")

        def run_phase(*args, **options):
            if args == verify_cmd:
                options["stdout"].write(json.dumps(receipt).encode())

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary = root / "summary"
            summary.mkdir()
            current = {}
            for path in inputs:
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(f"current marker fixture for {path}")
                current[path] = hashlib.sha256(file.read_bytes()).hexdigest()
            for path, digest in archived.items():
                data = (dispatch.ROOT / path).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data + b" " if tamper_archive and path.endswith("persistent-jacket.json")
                                 else data)

            with (patch.object(dispatch, "ROOT", root),
                  patch.object(dispatch, "PACKET_RUNTIME_SHA256", hashlib.sha256(fixture).hexdigest()),
                  patch.object(dispatch, "fetch_blob_paths") as blobs,
                  patch.object(dispatch, "run", side_effect=run_phase) as command,
                  patch.object(dispatch.subprocess, "check_output", return_value=fixture) as runtime,
                  patch.object(dispatch.subprocess, "run") as sparse):
                if tamper_archive:
                    with self.assertRaises(ValueError):
                        dispatch.hydrate(mode, self.head, summary)
                    self.assertFalse((summary / "archived-global-inputs.json").exists())
                    return
                dispatch.hydrate(mode, self.head, summary)

            fetched = [call.args for call in blobs.call_args_list]
            self.assertEqual(fetched[:2], [(dispatch.PACKET, packet_paths),
                                           (dispatch.PRODUCER, [*producer_paths, freeze, supplier])])
            if archived:
                self.assertEqual(len(fetched), 3)
                self.assertEqual(fetched[2][0], self.head)
                self.assertCountEqual(fetched[2][1], archived)
            else:
                self.assertEqual(len(fetched), 2)
            runtime.assert_called_once()
            self.assertEqual(runtime.call_args.args[0],
                             ["git", "cat-file", "blob",
                              f"{dispatch.PACKET}:{dispatch.PACKET_DIR}/runtime.json"])
            self.assertEqual(runtime.call_args.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")
            sparse.assert_called_once()
            self.assertEqual(sparse.call_args.args[0],
                             ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
            self.assertEqual(sparse.call_args.kwargs["cwd"], root)
            self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                             {*dispatch.BASE_PATHS, "/experiments/",
                              "/configs/mechanical-r2/cad-requirements-lock.txt", f"/{supplier}",
                              *(f"/{path}" for path in archived)})
            self.assertEqual([call.args for call in command.call_args_list], [
                ("git", "-c", "gc.auto=0", "fetch", "--depth=1", "--no-tags",
                 "--no-recurse-submodules", "--filter=blob:none", dispatch.ORIGIN,
                 dispatch.PRODUCER, dispatch.PACKET),
                verify_cmd,
            ])
            self.assertEqual((summary / "input-verification.json").read_bytes(),
                             json.dumps(receipt).encode())
            current_receipt = json.loads((summary / "current-source-inputs.json").read_text())
            self.assertEqual(current_receipt, dict(mode=mode, head=self.head,
                                                  eligible_final_verdict=False, hashes=current))
            archive_receipt = summary / "archived-global-inputs.json"
            if archived:
                self.assertEqual(json.loads(archive_receipt.read_text()),
                                 dict(mode=mode, head=self.head, eligible_final_verdict=False,
                                      hashes=archived))
            else:
                self.assertFalse(archive_receipt.exists())

    def test_controls_inputs_materialize_and_hash_only_current_source(self):
        self.assert_current_native_inputs(CONTROLS_MODE, CONTROLS_INPUTS)

    def test_state_inputs_materialize_and_hash_only_current_source(self):
        self.assert_current_native_inputs(STATE_MODE, STATE_INPUTS)

    def test_owned_inputs_materialize_and_hash_only_current_source(self):
        self.assert_current_native_inputs(OWNED_MODE, OWNED_INPUTS)

    def assert_current_native_inputs(self, mode, inputs):
        self.assertIn(mode, dispatch.MODES, "Missing current-source hydration mode")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary = root / "summary"
            summary.mkdir()
            expected_hashes = {}
            for path in inputs:
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(f"fixture for {path}")
                expected_hashes[path] = hashlib.sha256(file.read_bytes()).hexdigest()
            with (patch.object(dispatch, "ROOT", root),
                  patch.object(dispatch, "fetch_blob_paths") as blobs,
                  patch.object(dispatch, "run") as commanded,
                  patch.object(dispatch.subprocess, "run") as sparse):
                dispatch.hydrate(mode, self.head, summary)

            sparse.assert_called_once()
            self.assertEqual(sparse.call_args.args[0],
                             ["git", "sparse-checkout", "set", "--no-cone", "--stdin"])
            self.assertEqual(sparse.call_args.kwargs["cwd"], root)
            self.assertEqual(set(sparse.call_args.kwargs["input"].splitlines()),
                             {"/experiments/", "/configs/mechanical-r2/cad-requirements-lock.txt",
                              *dispatch.BASE_PATHS})
            commanded.assert_not_called()
            if mode in (STATE_MODE, OWNED_MODE):
                blobs.assert_not_called()
            for call in blobs.call_args_list:
                revision, paths = call.args
                self.assertEqual(revision, self.head)
                self.assertTrue(set(paths) <= set(inputs) | {"experiments"}
                                | {path.strip("/") for path in dispatch.BASE_PATHS})
            receipt = json.loads((summary / "input-verification.json").read_text())
            self.assertEqual(receipt["mode"], mode)
            self.assertEqual(receipt["head"], self.head)
            self.assertIs(receipt["eligible_final_verdict"], False)
            self.assertEqual(receipt["hashes"], expected_hashes)

    def test_controls_dispatch_routes_native_phases_and_retains_stage_diagnostics(self):
        self.assert_native_dispatch(CONTROLS_MODE, "run-controls-native")

    def test_state_dispatch_routes_native_phases_and_retains_stage_diagnostics(self):
        self.assert_native_dispatch(STATE_MODE, "run-state-native")

    def test_owned_dispatch_routes_native_phases_and_retains_stage_diagnostics(self):
        self.assert_native_dispatch(OWNED_MODE, "run-owned-native")

    def test_source_dispatch_routes_native_phases_and_retains_stage_diagnostics(self):
        self.assert_native_dispatch(SOURCE_MODE, "run-source-native")

    def test_pair_local_dispatch_routes_native_phases_and_retains_stage_diagnostics(self):
        self.assert_native_dispatch(PAIR_LOCAL_MODE, "run-pair-local-native")

    def test_corpus_dispatch_routes_native_phases_and_retains_stage_diagnostics(self):
        self.assert_native_dispatch(CORPUS_MODE, "run-interface-corpus-native")

    def test_source_positive_dispatch_guards_three_phases_for_one_case_action(self):
        self.assert_native_dispatch(SOURCE_POSITIVE_MODE, "run-source-positive-native")

    def assert_native_dispatch(self, mode, action):
        self.assertIn(mode, dispatch.MODES, "Missing native execution mode")
        ref = f"refs/heads/dispatch/mechanical-r2/{mode}"
        message = f"Dispatch mechanical R2 {mode}"
        request = dict(schema_version=1, mode=mode, event="push",
                       source_commit=self.parent)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / "event.json"
            event.write_text(json.dumps({**self.event, "head_commit": {"message": message}}))
            evidence = root / "evidence"
            output = evidence / "stage" / mode
            env = {**self.env, "GITHUB_REF": ref, "DISPATCH_EVIDENCE": str(evidence),
                   "GITHUB_EVENT_PATH": str(event), "GITHUB_RUN_ID": "20"}
            observed = []

            def guarded_phase(policy, phase, command, job_id, summary):
                self.assertEqual(policy.name, f"{mode}-policy.json")
                self.assertEqual(job_id, f"{mode}-20-{phase}")
                self.assertEqual(summary, evidence / "summary")
                observed.append((phase, command[3:]))
                if phase == "execution":
                    output.mkdir()
                    if mode in (STATE_MODE, OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE):
                        (output / "over-budget.json").write_bytes(
                            b" " * (dispatch.DIAGNOSTIC_FILE_BYTES + 1))
                    (output / "manifest.json").write_text(
                        '{"eligible_final_verdict": false, "status": "controls-passed"}')

            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch.platform, "system", return_value="Linux"),
                  patch.object(dispatch.platform, "machine", return_value="x86_64"),
                  patch.object(dispatch.platform, "freedesktop_os_release",
                               return_value={"ID": "ubuntu", "VERSION_ID": "24.04"}),
                  patch.object(dispatch, "git", side_effect=[
                      f"{self.head} {self.parent}", json.dumps(request), message,
                      f"A\tconfigs/dispatch/{mode}-request.json"]),
                  patch.object(dispatch, "dispatch", side_effect=guarded_phase),
                  patch.object(dispatch, "read_run_history") as history):
                dispatch.main()
            history.assert_called_once_with(ref.removeprefix("refs/heads/"), self.head, 20,
                                            evidence / "summary")
            self.assertEqual(observed, [
                ("inputs", ["hydrate", mode, self.head, str(evidence / "summary")]),
                ("install", ["install", mode, str(evidence / "toolchain"),
                             str(evidence / "summary")]),
                ("execution", [action, str(evidence / "toolchain"),
                               str(evidence / "summary"), str(output)]),
            ])
            index = json.loads((evidence / "summary/result-index.json").read_text())
            self.assertIs(index["eligible_final_verdict"], False)
            self.assertEqual(index["files"][0]["summary_path"], "diagnostics/manifest.json")
            self.assertEqual((evidence / "summary/diagnostics/manifest.json").read_bytes(),
                             (output / "manifest.json").read_bytes())
            if mode in (STATE_MODE, OWNED_MODE, SOURCE_MODE, PAIR_LOCAL_MODE, CORPUS_MODE):
                self.assertFalse((evidence / "summary/diagnostics/over-budget.json").exists())
                self.assertEqual(index["diagnostics"]["omissions"],
                                 [{"path": "over-budget.json", "reason": "file-limit"}])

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
        predecessors = {
            "interface057-probe02": "interface057-probe01",
            "capture056-attempt06": "capture056-attempt05",
            CONTROLS_MODE: "interface057-probe02",
        }
        for mode, predecessor in predecessors.items():
            current = dispatch.CONFIG / f"{mode}-policy.json"
            self.assertEqual(current.read_bytes(), (dispatch.CONFIG / f"{predecessor}-policy.json").read_bytes())
            policy = dispatch.check_policy(current)
            self.assertGreater(policy["scratch_limit_mib"], 500)
            self.assertLessEqual(policy["memory_limit_mib"], 4096)
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "policy.json"
            dispatch.json_write(candidate, dict(max_concurrent_jobs=2, min_free_disk_gib=6,
                                                min_available_memory_mib=2048))
            with self.assertRaises(ValueError):
                dispatch.check_policy(candidate)

    def test_state_policy_is_byte_identical_to_existing_native_policy(self):
        policy = dispatch.CONFIG / f"{STATE_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 060 policy")
        for existing in (CONTROLS_MODE, "interface057-probe02"):
            self.assertEqual(policy.read_bytes(),
                             (dispatch.CONFIG / f"{existing}-policy.json").read_bytes())
        self.assertEqual(dispatch.check_policy(policy)["max_concurrent_jobs"], 1)

    def test_owned_policy_is_byte_identical_to_existing_native_policy(self):
        policy = dispatch.CONFIG / f"{OWNED_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 061 policy")
        self.assertEqual(hashlib.sha256(policy.read_bytes()).hexdigest(),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{STATE_MODE}-policy.json").read_bytes())

    def test_source_policy_is_byte_identical_to_existing_native_policy(self):
        policy = dispatch.CONFIG / f"{SOURCE_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 062 policy")
        self.assertEqual(hashlib.sha256(policy.read_bytes()).hexdigest(),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{OWNED_MODE}-policy.json").read_bytes())

    def test_pair_local_policy_is_byte_identical_to_existing_native_policy(self):
        policy = dispatch.CONFIG / f"{PAIR_LOCAL_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 063 policy")
        self.assertEqual(hashlib.sha256(policy.read_bytes()).hexdigest(),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{SOURCE_MODE}-policy.json").read_bytes())

    def test_corpus_policy_is_byte_identical_to_existing_native_policy(self):
        policy = dispatch.CONFIG / f"{CORPUS_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 064 policy")
        self.assertEqual(hashlib.sha256(policy.read_bytes()).hexdigest(),
                         "19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a")
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{PAIR_LOCAL_MODE}-policy.json").read_bytes())

    def test_source_positive_policy_is_byte_identical_to_corpus_policy(self):
        policy = dispatch.CONFIG / f"{SOURCE_POSITIVE_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 065 policy")
        self.assertEqual(policy.read_bytes(),
                         (dispatch.CONFIG / f"{CORPUS_MODE}-policy.json").read_bytes())

    def test_owned_execution_keeps_default_shared_dispatch_and_create_only_receipts(self):
        policy = dispatch.CONFIG / f"{OWNED_MODE}-policy.json"
        self.assertTrue(policy.is_file(), "Missing stage 061 policy")
        cli = [sys.executable, "-B", str(dispatch.VENDOR / "scripts/job_dispatch.py")]
        args = ["--workspace", str(dispatch.ROOT), "--policy", str(policy)]
        job = f"{OWNED_MODE}-20-execution"
        command = ["fixed-native-command"]
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory)

            def invoke(argv, stdout):
                stdout.write(b'{"status":"succeeded"}')
                return subprocess.CompletedProcess(argv, 0)

            with patch.object(dispatch.subprocess, "run", side_effect=invoke) as child:
                dispatch.dispatch(policy, "execution", command, job, summary)
                self.assertEqual([call.args[0] for call in child.call_args_list],
                                 [[*cli, "check", *args],
                                  [*cli, "run", *args, "--job-id", job, "--", *command]])
                original = (summary / "execution-status.json").read_bytes()
                with self.assertRaises(FileExistsError):
                    dispatch.dispatch(policy, "execution", command, job, summary)
                self.assertEqual(child.call_count, 2)
                self.assertEqual((summary / "execution-status.json").read_bytes(), original)

    def test_native_cache_miss_reaches_admitted_install_without_a_setup_download(self):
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
                  patch.object(dispatch.platform, "freedesktop_os_release",
                               return_value={"ID": "ubuntu", "VERSION_ID": "24.04"}),
                  patch.object(dispatch, "dispatch", side_effect=[None, RuntimeError("stop in install")]) as phase,
                  patch.object(dispatch, "read_run_history") as history):
                with self.assertRaisesRegex(RuntimeError, "stop in install"):
                    dispatch.main()
                history.assert_called_once()
                self.assertEqual([call.args[1] for call in phase.call_args_list], ["inputs", "install"])
                self.assertEqual(phase.call_args.args[2][3], "install")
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
                  patch.object(dispatch.platform, "freedesktop_os_release",
                               return_value={"ID": "ubuntu", "VERSION_ID": "22.04"}),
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
            output = root / "stage/interface057-probe02"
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

    def test_bootstrap_selects_compatible_installed_interpreter(self):
        selector = dispatch.HERE / "select_hosted_python.sh"
        with tempfile.TemporaryDirectory() as directory:
            candidates = [Path(directory) / name for name in ("old", "compatible")]
            for index, candidate in enumerate(candidates):
                candidate.write_text(f"#!/bin/sh\nexit {1 - index}\n")
                candidate.chmod(0o700)
            command = ["bash", "-c", 'source "$1"; shift; select_hosted_python "$@"',
                       "test", str(selector), *map(str, candidates)]
            result = subprocess.check_output(command, text=True).strip()
            self.assertEqual(result, str(candidates[1]))
            self.assertEqual(subprocess.run(command[:-1], capture_output=True).returncode, 1)

    def test_download_validates_length_and_digest_before_use(self):
        payload = b"fake archive"
        digest = hashlib.sha256(payload).hexdigest()
        cases = ((payload, len(payload), digest, None),
                 (b"tampered!", len(payload), digest, "size or digest"),
                 (payload, len(payload) - 1, digest, "reviewed size"))
        for actual, size, sha256, error in cases:
            with (self.subTest(error=error), tempfile.TemporaryDirectory() as directory,
                  patch.object(native.urllib.request, "urlopen", return_value=io.BytesIO(actual))):
                archive = Path(directory) / "archive"
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        native.download_archive(archive, size=size, sha256=sha256)
                else:
                    native.download_archive(archive, size=size, sha256=sha256)
                    self.assertEqual(archive.read_bytes(), payload)

    @staticmethod
    def make_native_archive(path, members):
        with tarfile.open(path, "w:gz") as archive:
            for name, kind, value in members:
                member = tarfile.TarInfo(name)
                member.type = kind
                member.mode = 0o755
                if member.isreg():
                    member.size = len(value)
                    archive.addfile(member, io.BytesIO(value))
                else:
                    if member.issym() or member.islnk():
                        member.linkname = value
                    archive.addfile(member)

    def test_native_archive_extracts_into_create_only_private_prefix(self):
        regular = ("./bin/python3.11", tarfile.REGTYPE, b"synthetic interpreter")
        hardlink = ("./bin/python3", tarfile.LNKTYPE, "./bin/python3.11")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "python.tar.gz"
            self.make_native_archive(archive, [regular, hardlink])
            prefix = root / "private/Python/3.11.15/x64"
            executable = native.extract_runtime(archive, prefix)
            self.assertEqual(executable.resolve(), (prefix / "bin/python3.11").resolve())
            self.assertEqual((prefix / "bin/python3").stat().st_ino, executable.stat().st_ino)
            with self.assertRaises(FileExistsError):
                native.extract_runtime(archive, prefix)

    def test_native_archive_denies_unsafe_paths_links_and_unusable_runtimes(self):
        regular = ("bin/python3.11", tarfile.REGTYPE, b"fake")
        cases = (
            ([("../outside", tarfile.REGTYPE, b"escape")], 100, "Invalid Python archive path"),
            ([("/outside", tarfile.REGTYPE, b"escape")], 100, "Invalid Python archive path"),
            ([("link", tarfile.SYMTYPE, "../outside")], 100, "outside"),
            ([("link", tarfile.LNKTYPE, "../outside")], 100, "outside"),
            ([("redirect", tarfile.SYMTYPE, "bin"), ("redirect/aliased", tarfile.REGTYPE, b"bad")],
             100, "symlink parent"),
            ([regular, regular], 100, "Duplicate path"),
            ([regular], 3, "scratch budget"),
            ([], 100, "lacks an executable"),
        )
        for members, maximum, message in cases:
            with self.subTest(message=message), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                archive = root / "python.tar.gz"
                self.make_native_archive(archive, members)
                with self.assertRaisesRegex((ValueError, RuntimeError, tarfile.FilterError), message):
                    native.extract_runtime(archive, root / "private", maximum_bytes=maximum)
                self.assertFalse((root / "outside").exists())

    def test_native_cache_hit_avoids_download_and_cache_miss_uses_private_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {"RUNNER_TOOL_CACHE": str(root / "cache"), "TMPDIR": str(root / "scratch")}
            tools, summary = root / "tools", root / "summary"
            summary.mkdir()
            executable = root / "cache/Python/3.11.15/x64/bin/python"
            executable.parent.mkdir(parents=True)
            executable.touch(mode=0o700)
            (executable.parent.parent / "lib").mkdir()
            with (patch.object(native, "download_archive") as download,
                  patch.object(native, "runtime_identity", return_value={"version": native.VERSION, "pip": "test"})):
                result, identity = native.native_python(env, tools, summary)
            self.assertEqual(result, executable)
            self.assertEqual(identity["backend"], "runner-tool-cache")
            download.assert_not_called()
            (summary / "native-runtime-source.json").unlink()
            executable.unlink()
            prefix = tools / "Python/3.11.15/x64"
            archive = root / "scratch" / native.FILENAME
            archive.parent.mkdir()
            (prefix / "lib").mkdir(parents=True)
            fixture = {"version": native.VERSION, "prefix": str(prefix), "base_prefix": str(prefix)}
            env.update(LD_LIBRARY_PATH="/existing/loader", UNRELATED="keep")
            child_env = {**env, "LD_LIBRARY_PATH": f"{(prefix / 'lib').resolve()}:/existing/loader"}
            with (patch.object(native, "download_archive", side_effect=lambda path: path.touch()) as download,
                  patch.object(native, "extract_runtime", return_value=prefix / "bin/python") as extract,
                  patch.object(native.subprocess, "run", return_value=Mock(returncode=0)) as ensurepip,
                  patch.object(native, "runtime_identity",
                               side_effect=[{**fixture, "pip": None}, {**fixture, "pip": "test"}]) as identify):
                result, identity = native.native_python(env, tools, summary)
            ensurepip.assert_called_once_with([prefix / "bin/python", "-I", "-m", "ensurepip"],
                                             check=True, timeout=60, env=child_env)
            self.assertEqual([call.args[2] for call in identify.call_args_list], [child_env, child_env])
            self.assertEqual(env["LD_LIBRARY_PATH"], "/existing/loader")
            self.assertEqual(result, prefix / "bin/python")
            self.assertEqual(identity["archive_sha256"], native.ARCHIVE_SHA256)
            download.assert_called_once_with(archive)
            extract.assert_called_once_with(archive, prefix)
            self.assertFalse(archive.exists())

    def test_chromium_source_uses_exact_official_generation(self):
        pin = json.loads(dispatch.CHROMIUM_PIN.read_text())
        self.assertEqual(pin["source_commit"], "36f1592288604a916bf174e9b85db2660b819035")
        self.assertEqual(pin["position"], 1763926)
        self.assertEqual(pin["version"], "161.0.8206.0")
        self.assertEqual(pin["archive_bytes"], 264959821)
        self.assertEqual(pin["archive_md5_base64"], "msTdlFB4lQgxIau5wDDTHQ==")
        self.assertEqual(pin["archive_crc32c_base64"], "a/T1kw==")
        self.assertEqual(chromium.snapshot_url(pin),
                         "https://storage.googleapis.com/download/storage/v1/b/"
                         "chromium-browser-snapshots/o/Linux_x64%2F1763926%2Fchrome-linux.zip"
                         "?generation=1796591707931484&alt=media")

    def test_chromium_download_checks_size_md5_and_observed_generation(self):
        fixture = b"fixture"
        pin = json.loads(dispatch.CHROMIUM_PIN.read_text())
        pin.update(archive_bytes=len(fixture),
                   archive_md5_base64=base64.b64encode(hashlib.md5(fixture).digest()).decode())
        for data, generation, message in (
                (fixture, pin["generation"], None),
                (fixture, "0", "generation differs"),
                (b"tamper!", pin["generation"], "size or MD5"),
                (b"unexpected extra bytes", pin["generation"], "reviewed size")):
            response = io.BytesIO(data)
            response.headers = {"x-goog-generation": generation}
            with (self.subTest(message=message), tempfile.TemporaryDirectory() as directory,
                  patch.object(chromium.urllib.request, "urlopen", return_value=response)):
                archive = Path(directory) / "snapshot.zip"
                if message:
                    with self.assertRaisesRegex(ValueError, message):
                        chromium.download_snapshot(archive, pin)
                else:
                    self.assertEqual(chromium.download_snapshot(archive, pin),
                                     hashlib.sha256(fixture).hexdigest())
                    self.assertEqual(archive.read_bytes(), fixture)

    def test_chromium_extraction_is_create_only_and_rejects_escape_and_special_files(self):
        browser_path = "chrome-linux/chrome"
        for name, kind, maximum, message in (
                (browser_path, stat.S_IFREG, 100, None),
                ("chrome-linux/../../escape", stat.S_IFREG, 100, "Unsafe"),
                ("/chrome-linux/chrome", stat.S_IFREG, 100, "Unsafe"),
                (browser_path, stat.S_IFLNK, 100, "Unsafe"),
                (browser_path, stat.S_IFREG, 1, "scratch budget")):
            with self.subTest(name=name, kind=kind, limit=maximum), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                archive = root / "snapshot.zip"
                entry = zipfile.ZipInfo(name)
                entry.external_attr = (kind | 0o755) << 16
                with zipfile.ZipFile(archive, "w") as package:
                    package.writestr(entry, b"fixture")
                if message:
                    with self.assertRaisesRegex(ValueError, message):
                        chromium.extract_snapshot(archive, root / "private", maximum_bytes=maximum)
                    self.assertFalse((root / "escape").exists())
                else:
                    browser = chromium.extract_snapshot(archive, root / "private", maximum_bytes=maximum)
                    self.assertEqual(browser, root / "private" / browser_path)
                    self.assertTrue(os.access(browser, os.X_OK))
                    with self.assertRaises(FileExistsError):
                        chromium.extract_snapshot(archive, root / "private", maximum_bytes=maximum)

    def test_snapshot_version_accepts_only_exact_unbranded_chromium(self):
        version = "161.0.8206.0"
        with tempfile.TemporaryDirectory() as directory:
            browser = Path(directory) / "chrome"
            browser.touch(mode=0o700)
            for output in (f"Chromium {version}", f"Google Chrome for Testing {version}", "Chromium 160.0.0.0"):
                with self.subTest(output=output), patch.object(
                        chromium.subprocess, "run", return_value=Mock(stdout=output + "\n", returncode=0)):
                    if output == f"Chromium {version}":
                        self.assertEqual(chromium.snapshot_version(browser, version), output)
                    else:
                        with self.assertRaisesRegex(ValueError, "Expected unbranded Chromium"):
                            chromium.snapshot_version(browser, version)

    def test_runtime_identity_requires_correct_loader_environment_and_library_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prefix = root / "native"
            library = prefix / "lib/libpython3.11.so.1.0"
            library.parent.mkdir(parents=True)
            library.touch()
            foreign = root / "libpython3.11.so.1.0"
            foreign.touch()
            script = root / "fake-python"
            script.write_text(f"""#!{sys.executable}
import os
from pathlib import Path
if os.environ["LD_LIBRARY_PATH"] != os.environ["EXPECTED_LOADER"]:
    raise SystemExit(42)
if os.environ["UNRELATED"] != "keep":
    raise SystemExit(43)
print(Path(os.environ["IDENTITY"]).read_text())
""")
            script.chmod(0o700)
            fixture = root / "identity.json"
            env = {**os.environ, "LD_LIBRARY_PATH": "/parent/loader",
                   "EXPECTED_LOADER": f"{library.parent.resolve()}:/parent/loader",
                   "IDENTITY": str(fixture), "UNRELATED": "keep"}
            def write_identity(mapped):
                fixture.write_text(json.dumps({"version": native.VERSION, "prefix": str(prefix),
                                                "base_prefix": str(prefix), "pip": "test",
                                                "mapped_libraries": [str(mapped)]}))
            write_identity(library)
            with self.assertRaises(subprocess.CalledProcessError) as missing:
                native.runtime_identity(script, prefix, env)
            self.assertEqual(missing.exception.returncode, 42)
            child_env = native.loader_environment(prefix, env)
            self.assertEqual(native.runtime_identity(script, prefix, child_env)["mapped_libpython"],
                             str(library.resolve()))
            write_identity(foreign)
            with self.assertRaisesRegex(RuntimeError, "must load libpython from"):
                native.runtime_identity(script, prefix, child_env)

    def test_native_install_and_separately_admitted_execution_use_child_loader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools, summary = root / "tools", root / "summary"
            summary.mkdir()
            prefix = tools / "Python/3.11.15/x64"
            (prefix / "lib").mkdir(parents=True)
            library = (prefix / "lib/libpython3.11.so.1.0").resolve()
            native_record = {"prefix": str(prefix), "expected_prefix": str(prefix),
                             "mapped_libpython": str(library), "pip": "test"}
            venv, output = tools / "venv", root / "output"
            venv_record = {"prefix": str(venv), "base_prefix": str(prefix),
                           "mapped_libpython": str(library), "pip": "test"}
            env = {"LD_LIBRARY_PATH": "/original", "UNRELATED": "keep"}
            expected = {**env, "LD_LIBRARY_PATH": f"{library.parent}:/original"}
            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch, "native_python", return_value=(prefix / "bin/python", native_record)),
                  patch.object(dispatch, "runtime_identity", return_value=venv_record) as identify,
                  patch.object(dispatch, "run") as child):
                dispatch.install(dispatch.MODES[0], tools, summary)
                dispatch.json_write(summary / "toolchain.json", {"native_runtime": native_record, "venv": venv_record})
                dispatch.run_native(tools, summary, output)
                self.assertEqual(dict(os.environ), env)
            self.assertEqual([call.args[3] for call in child.call_args_list],
                             ["venv", "install", "check", "verify-python",
                              "experiments.mechanical_r2_interface_probe"])
            self.assertTrue(all(call.kwargs["env"] == expected for call in child.call_args_list))
            self.assertTrue(all(call.args[2] == expected for call in identify.call_args_list))
            self.assertEqual(child.call_args.args[-1], str(output))

    def test_native_controls_module_uses_verified_venv_and_scoped_loader(self):
        self.assert_native_module_uses_verified_loader(CONTROLS_MODULE)

    def test_native_state_module_uses_verified_venv_and_scoped_loader(self):
        self.assertEqual(getattr(dispatch, "STATE_MODULE", None), STATE_MODULE)
        self.assert_native_module_uses_verified_loader(STATE_MODULE)

    def test_native_owned_module_uses_verified_venv_and_scoped_loader(self):
        self.assertEqual(getattr(dispatch, "OWNED_MODULE", None), OWNED_MODULE)
        self.assert_native_module_uses_verified_loader(OWNED_MODULE)

    def test_native_source_module_uses_verified_venv_and_scoped_loader(self):
        self.assertEqual(getattr(dispatch, "SOURCE_MODULE", None), SOURCE_MODULE)
        self.assert_native_module_uses_verified_loader(SOURCE_MODULE)

    def test_native_pair_local_module_uses_verified_venv_and_scoped_loader(self):
        self.assertEqual(getattr(dispatch, "PAIR_LOCAL_MODULE", None), PAIR_LOCAL_MODULE)
        self.assert_native_module_uses_verified_loader(PAIR_LOCAL_MODULE)

    def test_native_corpus_module_uses_verified_venv_and_scoped_loader(self):
        self.assertEqual(getattr(dispatch, "CORPUS_MODULE", None), CORPUS_MODULE)
        self.assert_native_module_uses_verified_loader(CORPUS_MODULE)

    def test_native_source_positive_module_uses_verified_venv_and_scoped_loader(self):
        self.assertEqual(getattr(dispatch, "SOURCE_POSITIVE_MODULE", None), SOURCE_POSITIVE_MODULE)
        self.assert_native_module_uses_verified_loader(SOURCE_POSITIVE_MODULE)

    def assert_native_module_uses_verified_loader(self, module):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools, summary, output = (root / name for name in ("tools", "summary", "output"))
            summary.mkdir()
            prefix = tools / "Python/3.11.15/x64"
            library = prefix / "lib/libpython3.11.so.1.0"
            library.parent.mkdir(parents=True)
            venv = tools / "venv"
            python = venv / "bin/python"
            native_record = {"expected_prefix": str(prefix), "mapped_libpython": str(library)}
            venv_record = {"prefix": str(venv), "base_prefix": str(prefix),
                           "mapped_libpython": str(library), "pip": "test"}
            dispatch.json_write(summary / "toolchain.json",
                                {"native_runtime": native_record, "venv": venv_record})
            env = {"LD_LIBRARY_PATH": "/original"}
            expected = {"LD_LIBRARY_PATH": f"{library.parent.resolve()}:/original"}
            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch, "runtime_identity", return_value=venv_record) as identify,
                  patch.object(dispatch, "run") as child):
                dispatch.run_native(tools, summary, output, module=module)
                identify.assert_called_once_with(python, prefix, expected, venv=venv)
                child.assert_called_once_with(str(python), "-B", "-m", module,
                                              "--output", str(output), env=expected)
                self.assertEqual(dict(os.environ), env)

                child.reset_mock()
                identify.return_value = {**venv_record, "mapped_libpython": "/wrong/libpython"}
                with self.assertRaisesRegex(RuntimeError, "Native runtime identity changed"):
                    dispatch.run_native(tools, summary, output, module=module)
                child.assert_not_called()

    def test_verified_chromium_receipt_survives_extraction_and_version_failure(self):
        pin = json.loads(dispatch.CHROMIUM_PIN.read_text())
        observed = "f" * 64
        for phase in ("extraction", "version"):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                browser = root / "chrome"
                browser.touch(mode=0o700)
                failure = ValueError("fixture extraction failed") if phase == "extraction" else None
                def download(path, candidate):
                    path.touch()
                    self.assertEqual(candidate, pin)
                    return observed
                with (patch.object(chromium, "download_snapshot", side_effect=download),
                      patch.object(chromium, "extract_snapshot", return_value=browser, side_effect=failure),
                      patch.object(chromium.subprocess, "run",
                                   return_value=Mock(stdout="Google Chrome for Testing", returncode=0))):
                    with self.assertRaisesRegex(ValueError, "fixture extraction failed|Expected unbranded"):
                        chromium.install_snapshot(pin, root, root, root)
                acquisition = json.loads((root / "chromium-archive-acquisition.json").read_text())
                self.assertEqual(acquisition["observed_sha256"], observed)
                self.assertEqual({name: acquisition[name] for name in pin}, pin)
                version = root / "chromium-version.json"
                if phase == "version":
                    self.assertEqual(json.loads(version.read_text()), {
                        "expected": "Chromium 161.0.8206.0", "observed": "Google Chrome for Testing", "exit_code": 0})
                else:
                    self.assertFalse(version.exists())

    @unittest.skipUnless(sys.platform == "linux", "Linux Chromium uses sockaddr_un.sun_path")
    def test_capture_socket_alias_fits_and_writes_into_admitted_scratch(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory) / ("scratch-" + "x" * 96)
            chrome_dir = Path("org.chromium.Chromium.fixture")
            (scratch / chrome_dir).mkdir(mode=0o700, parents=True)
            scratch.chmod(0o700)
            real_socket = scratch / chrome_dir / "SingletonSocket"
            self.assertGreaterEqual(len(os.fsencode(real_socket)), 108)
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
                with self.assertRaisesRegex(OSError, "AF_UNIX path too long"):
                    listener.bind(str(real_socket))
                alias_context = getattr(dispatch, "capture_temp_alias", None)
                browser_environment = getattr(dispatch, "capture_browser_environment", None)
                self.assertTrue(callable(alias_context), "Missing outer capture alias ownership")
                self.assertTrue(callable(browser_environment), "Missing capture child alias mapping")
                original = {"TMPDIR": str(scratch), "TMP": "old-tmp", "TEMP": "old-temp"}
                with alias_context() as alias_parent:
                    alias_parent = Path(alias_parent)
                    self.assertEqual(stat.S_IMODE(alias_parent.stat().st_mode), 0o700)
                    env = browser_environment(original, alias_parent)
                    alias = Path(env["TMPDIR"])
                    self.assertEqual(alias.parent, alias_parent)
                    self.assertEqual(alias.readlink(), scratch)
                    with self.assertRaises(FileExistsError):
                        browser_environment(original, alias_parent)
                    self.assertEqual({env[key] for key in ("TMPDIR", "TMP", "TEMP")}, {str(alias)})
                    self.assertEqual(original, {"TMPDIR": str(scratch), "TMP": "old-tmp", "TEMP": "old-temp"})
                    short_socket = alias / chrome_dir / "SingletonSocket"
                    self.assertLess(len(os.fsencode(short_socket)), 108)
                    listener.settimeout(2)
                    listener.bind(str(short_socket))
                    listener.listen()
                    self.assertTrue(stat.S_ISSOCK(real_socket.lstat().st_mode))
                    self.assertEqual(real_socket.stat().st_ino, short_socket.stat().st_ino)
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.settimeout(2)
                        client.connect(str(short_socket))
                        with listener.accept()[0] as connection:
                            connection.settimeout(2)
                            client.sendall(b"r2")
                            self.assertEqual(connection.recv(2, socket.MSG_WAITALL), b"r2")
                self.assertFalse(alias_parent.exists())
                self.assertTrue(real_socket.exists())

    def test_capture_alias_lifetime_wraps_failed_or_terminated_execution_only(self):
        browser_environment = getattr(dispatch, "capture_browser_environment", None)
        self.assertTrue(callable(browser_environment), "Missing capture child alias mapping")
        for label in ("failed", "terminated"):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                scratch = root / "scratch"
                scratch.mkdir(mode=0o700)
                canary = root / "unrelated"
                canary.write_text("retain")
                event = root / "event.json"
                event.write_text(json.dumps(self.event))
                request = dict(schema_version=1, mode=self.mode, event="push",
                               source_commit=self.parent)
                env = {**self.env, "GITHUB_RUN_ID": "20", "GITHUB_EVENT_PATH": str(event),
                       "DISPATCH_EVIDENCE": str(root / "evidence")}
                phases, owners = [], []

                def guarded_phase(_policy, phase, command, _job_id, _summary):
                    phases.append(phase)
                    if phase != "execution":
                        self.assertEqual(len(command), 7)
                        return
                    alias_parent = Path(command[-1])
                    self.assertTrue(alias_parent.is_dir(), "Execution requires a live outer alias parent")
                    owners.append(alias_parent)
                    child_env = browser_environment({"TMPDIR": str(scratch)}, alias_parent)
                    (Path(child_env["TMPDIR"]) / "checkpoint").write_text("owned payload")
                    raise RuntimeError(f"Dispatcher did not complete execution: {label}")

                with (patch.dict(os.environ, env, clear=True),
                      patch.object(dispatch, "CAPTURE", dispatch.ROOT / "synthetic-not-created"),
                      patch.object(dispatch.platform, "freedesktop_os_release",
                                   return_value={"ID": "ubuntu", "VERSION_ID": "22.04"}),
                      patch.object(dispatch.platform, "system", return_value="Linux"),
                      patch.object(dispatch.platform, "machine", return_value="x86_64"),
                      patch.object(dispatch, "git", side_effect=[
                          f"{self.head} {self.parent}", json.dumps(request),
                          dispatch.marker_subject(self.mode), f"A\t{dispatch.request_path(self.mode)}", ""]),
                      patch.object(dispatch, "read_run_history"),
                      patch.object(dispatch, "dispatch", side_effect=guarded_phase)):
                    self.assertEqual(self.mode, "capture056-attempt06", "Attempt 06 must have a new one-shot mode")
                    with self.assertRaisesRegex(RuntimeError, f"execution: {label}"):
                        dispatch.main()
                    self.assertEqual(dict(os.environ), env)
                self.assertEqual(phases, ["inputs", "install", "execution"])
                self.assertEqual(len(owners), 1)
                self.assertFalse(owners[0].exists())
                self.assertEqual((scratch / "checkpoint").read_text(), "owned payload")
                self.assertEqual(canary.read_text(), "retain")

    def test_only_capture_browser_child_gets_the_short_temp_environment(self):
        alias_context = getattr(dispatch, "capture_temp_alias", None)
        self.assertTrue(callable(alias_context), "Missing outer capture alias ownership")
        with tempfile.TemporaryDirectory() as directory, alias_context() as alias_parent:
            root = Path(directory)
            scratch = root / "scratch"
            scratch.mkdir(mode=0o700)
            summary = root / "summary"
            summary.mkdir()
            output = root / "capture-06"
            pins = {"browser": "/reviewed/chromium", "node_path": "/reviewed/node",
                    "chromium": "161.0.8206.0"}
            dispatch.json_write(summary / "toolchain.json", pins)
            env = {"TMPDIR": str(scratch), "TMP": "original-tmp", "TEMP": "original-temp"}
            server = Mock()
            server.poll.return_value = None
            response = Mock()
            response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            response.headers = {"X-Source-Commit": self.head}
            with (patch.dict(os.environ, env, clear=True),
                  patch.object(dispatch, "ROOT", root),
                  patch.object(dispatch, "CAPTURE", output),
                  patch.object(dispatch, "git", return_value=""),
                  patch.object(dispatch.subprocess, "Popen", return_value=server) as launch_server,
                  patch.object(dispatch.urllib.request, "build_opener") as opener,
                  patch.object(dispatch, "run", side_effect=RuntimeError("browser child fixture")) as browser):
                opener.return_value.open.return_value = response
                with self.assertRaisesRegex(RuntimeError, "browser child fixture"):
                    dispatch.capture(self.head, root / "tools", summary, Path(alias_parent))
                self.assertEqual(dict(os.environ), env)
            server_env = launch_server.call_args.kwargs["env"]
            self.assertEqual({key: server_env[key] for key in env}, env)
            child_env = browser.call_args.kwargs["env"]
            alias = Path(child_env["TMPDIR"])
            self.assertEqual(alias.parent, Path(alias_parent))
            self.assertEqual(alias.readlink(), scratch)
            self.assertEqual({child_env[key] for key in env}, {str(alias)})
            self.assertEqual(child_env["MECHANICAL_R2_OWNED_BROWSER"], pins["browser"])
            self.assertEqual(browser.call_args.args[:4],
                             (pins["node_path"], "--require", str(dispatch.HERE / "owned_browser_group.cjs"),
                              "tools/capture_mechanical_r2_system.cjs"))
            self.assertEqual(browser.call_args.args[-2:], (str(output), pins["browser"]))
            server.terminate.assert_called_once()
        script = (dispatch.ROOT / "tools/capture_mechanical_r2_system.cjs").read_text()
        self.assertRegex(script, r"chromiumSandbox:\s*true")
        self.assertNotIn("--no-sandbox", script)
        self.assertNotIn("--disable-setuid-sandbox", script)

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
