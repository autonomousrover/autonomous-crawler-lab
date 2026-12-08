"""Pure source/admission/result contracts for a dedicated PV071 native CI run.

No CAD, native tests, dependency installation or network action executes here.
The absent runner is an explicit test-first RED before any import.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = "tools/pv071_native_ci.py"
WORKFLOW_PATH = ".github/workflows/mechanical-r2.yml"
CLOSURE_PATH = "configs/mechanical-r2/pv071-native-ci-closure.json"
POLICY_PATH = "configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json"
LAUNCHER_PATH = "tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py"
TEST_MODULE = "test_mechanical_r2_pv_fork_native_071"
PRODUCER, EXECUTION = "a" * 40, "b" * 40
PRODUCER_TREE, EXECUTION_TREE = "c" * 40, "d" * 40
FIXED_INPUTS = {'experiments/mechanical_r2_cad.py': '4b68e80f293b57b718834b342df89efd8b122471b336434e8a7fd08f76b3e17d',
 'experiments/mechanical_r2_boolean.py': 'ac6921e3e540862207f0e4df64b48b113e4db5aa8a57a12db8807be0fff0e62b',
 'configs/mechanical-r2/cad-requirements-lock.txt': '94ac369b53ce8f61b9443a06126d0c2315431527a06f8b9b3b42ae78051b2e4b',
 'experiments/mechanical_r2_pv_fork_mount_native_071.py': '9f9d5d0a288e67cfcb67a84a4ad8c4ad79fe833730dd5d2c7868567d57ebe9d8',
 'tests/test_mechanical_r2_pv_fork_native_071.py': 'b681d010c889d4337466f234ab893df9ada5c0d28cc12b6dedc07940daea1a94',
 'tools/dispatch-mechanical-r2/install_native_python.py': '7c79faac4191f11b6e5b46d1aa426ce3e8d692e6e496f7ad24a4d7f74afe1677',
 'tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py': '517c65631de83c6cda2888d627b73a36398658af0cdf1cd1ef61271d9ef1f604',
 'tools/dispatch-mechanical-r2/vendor/references/dispatch-policy.json': '0e6312ae6049c494d58259f9f1ae59d29ccbc5a18b636dd122aa3581ee4c3398',
 'configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json': '19eb1e74d8a8f15de333dc9e35128a7d15bc3aa637218dad426a5bd1e7a66d6a'}
WORKFLOW_TEMPLATE = "name: Qualify PV071 native software\non:\n  push:\n    branches: ['ci/pv071-native-*']\npermissions:\n  contents: read\njobs:\n  native-method:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 30\n    steps:\n      - uses: actions/checkout@v7.0.1\n        with:\n          ref: ${{ github.sha }}\n          fetch-depth: 2\n          persist-credentials: false\n          sparse-checkout-cone-mode: false\n          sparse-checkout: |\n            .github/workflows/mechanical-r2.yml\n            tools/pv071_native_ci.py\n            tools/dispatch-mechanical-r2/install_native_python.py\n            tools/dispatch-mechanical-r2/vendor/scripts/job_dispatch.py\n            tools/dispatch-mechanical-r2/vendor/references/dispatch-policy.json\n            configs/dispatch/native-pcb8-local-trim070-attempt01-policy.json\n            configs/mechanical-r2/cad-requirements-lock.txt\n            configs/mechanical-r2/pv071-native-ci-closure.json\n            experiments/mechanical_r2_cad.py\n            experiments/mechanical_r2_boolean.py\n            experiments/mechanical_r2_pv_fork_mount_native_071.py\n            tests/test_mechanical_r2_pv_fork_native_071.py\n      - name: Run the guarded native method validation\n        run: python3 -B tools/pv071_native_ci.py orchestrate --out .tools/pv071-native-ci-evidence\n      - uses: actions/upload-artifact@v7.0.2\n        if: always()\n        with:\n          name: pv071-native-ci-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}\n          path: |\n            .tools/pv071-native-ci-evidence/summary/\n            .tools/pv071-native-ci-evidence/reports/\n            .tools/pv071-native-ci-evidence/logs/\n          include-hidden-files: true\n          if-no-files-found: error\n          retention-days: 14\n"
EXPECTED_METHODS = (
    "NativeConstructionTests.test_axial_and_zero_travel_reduce_to_independent_positive_cylinders",
    "NativeConstructionTests.test_driver_fixed_plane_clip_matches_independent_reference_and_end_state",
    "NativeConstructionTests.test_driver_rejects_wrong_initial_plane_and_travel_beyond_ending",
    "NativeConstructionTests.test_independent_boundary_parts_have_expected_volume_and_disjoint_interiors",
    "NativeConstructionTests.test_rectangle_witness_end_cylinders_and_inclusive_caps_are_real_material",
    "NativeConstructionTests.test_signed_oblique_sweeps_cover_height_regimes_and_independent_material",
    "SegmentContractTests.test_known_closure_validates_fixed_sources_without_loading_native",
    "SegmentContractTests.test_missing_unknown_and_partial_closure_fail_before_native_loading",
    "SegmentContractTests.test_segment_preserves_exact_signed_inputs_and_zero_motion",
    "SegmentContractTests.test_segment_rejects_invalid_or_out_of_domain_motion",
)
EXPECTED_IDS = [TEST_MODULE + "." + name for name in EXPECTED_METHODS]
THREADS = {name: "1" for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
           "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def passing_results():
    return {"schema_version": 1, "status": "completed", "producer": PRODUCER,
            "execution": EXECUTION, "require_native": True, "tests_run": 10,
            "selected_ids": list(EXPECTED_IDS), "started_ids": list(EXPECTED_IDS),
            "success_ids": list(EXPECTED_IDS), "failures": [], "errors": [], "skipped": [],
            "expected_failures": [], "unexpected_successes": [], "was_successful": True,
            "elapsed_seconds": 12.5, "child_timeout_seconds": 240}


class NativeCIContractTests(unittest.TestCase):
    def setUp(self):
        module = ROOT / RUNNER_PATH
        self.assertTrue(module.is_file(), "071 guarded native CI runner is unimplemented; hosted RED expected")
        spec = importlib.util.spec_from_file_location("pv071_native_ci_contract_subject", module)
        self.subject = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.subject
        spec.loader.exec_module(self.subject)
        self.work = Path(self.enterContext(TemporaryDirectory())) / "checkout"
        self.work.mkdir()
        for name, expected in FIXED_INPUTS.items():
            source = ROOT / name
            self.assertEqual(sha(source), expected)
            target = self.work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        (self.work / RUNNER_PATH).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(module, self.work / RUNNER_PATH)
        (self.work / WORKFLOW_PATH).parent.mkdir(parents=True, exist_ok=True)
        (self.work / WORKFLOW_PATH).write_text(WORKFLOW_TEMPLATE)
        native_contract = json.loads((ROOT / "research/evidence/mechanical-pv-fork-mount-071/preregistration/native-method/contract-v2.json").read_bytes())
        write_json(self.work / CLOSURE_PATH, native_contract["closure_exact_schema"])
        producer_files = {name: sha(self.work / name) for name in (*FIXED_INPUTS, RUNNER_PATH, CLOSURE_PATH)}
        self.context = {
            "repository": "pwdel/autonomous-crawler-lab", "runner_environment": "github-hosted",
            "event_name": "push", "run_id": "987654321", "run_attempt": "1",
            "ref": "refs/heads/ci/pv071-native-" + PRODUCER,
            "github_sha": EXECUTION, "head": EXECUTION, "parents": [PRODUCER],
            "message": "Qualify PV071 native software " + PRODUCER,
            "changes": ["M\t" + WORKFLOW_PATH],
            "producer_tree": PRODUCER_TREE, "execution_tree": EXECUTION_TREE,
            "producer_files": producer_files,
            "event": {"created": True, "deleted": False, "forced": False,
                      "before": "0" * 40, "after": EXECUTION,
                      "head_commit": {"message": "Qualify PV071 native software " + PRODUCER}},
        }
        self.env = {"RUNNER_TOOL_CACHE": str(self.work / "runner-tool-cache"),
                    "XDG_STATE_HOME": str(self.work / "shared-user-state"),
                    "TMPDIR": str(self.work / "original-host-tmp")}
        self.out = self.work / ".tools/pv071-native-ci-evidence"
        self.runtime = self.runtime_report()
        self.results = passing_results()
        self.admission = "ready"
        self.test_exit = 0
        self.log = b"Synthetic native CI log; no actual native work.\n"
        self.invoke = Mock(side_effect=self.respond)

    def runtime_report(self):
        lock = (self.work / "configs/mechanical-r2/cad-requirements-lock.txt").read_text()
        pins = dict(line.split("==", 1) for line in lock.splitlines() if line)
        base = self.work / "runner-tool-cache/Python/3.11.15/x64"
        return {"schema_version": 1, "python": "3.11.15", "system": "Linux", "machine": "x86_64",
                "lock_sha256": FIXED_INPUTS["configs/mechanical-r2/cad-requirements-lock.txt"],
                "pins": pins, "threads": dict(THREADS),
                "runtime_identity": {"version": "3.11.15", "prefix": str(self.out / "toolchain/venv"),
                                     "base_prefix": str(base), "mapped_libpython": str(base / "lib/libpython3.11.so.1.0"),
                                     "pip": "synthetic-observed-pip"},
                "toolchain_path": str(self.out / "toolchain"), "toolchain_bytes": 123456,
                "scratch_accounting": "dispatcher-owned TMPDIR only; retained toolchain reported separately"}

    def respond(self, argv, *, cwd, env):
        self.assertEqual(Path(cwd), self.work)
        argv = list(map(str, argv))
        self.assertEqual(argv[2], str(self.work / LAUNCHER_PATH))
        action = argv[3]
        if action == "check":
            status = {"status": self.admission, "active_jobs": [],
                      "policy": json.loads((self.work / POLICY_PATH).read_bytes()),
                      "state_root": str(Path(self.env["XDG_STATE_HOME"]) / "autonomousrover-dispatch"),
                      "telemetry": {"disk_free_bytes": 20 * 1024**3,
                                    "memory_available_bytes": 6 * 1024**3,
                                    "memory_is_estimate": False, "errors": []}}
            return subprocess.CompletedProcess(argv, 0 if self.admission == "ready" else 2,
                                               json.dumps(status).encode(), b"")
        self.assertEqual(action, "run")
        child = argv[argv.index("--") + 1:]
        phase = "install" if "install" in child else "tests"
        if phase == "install":
            write_json(self.out / "reports/runtime.json", self.runtime)
            code = 0
        else:
            write_json(self.out / "reports/tests.json", self.results)
            path = self.out / "logs/native-tests.log"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.log)
            code = self.test_exit
        checkpoint = self.out / "reports" / (phase + "-fixture-checkpoint.json")
        status = {"status": "succeeded" if code == 0 else "failed", "exit_code": code,
                  "job_id": "pv071-native-ci-987654321-" + phase,
                  "checkpoint": str(checkpoint), "reason": None}
        write_json(checkpoint, status)
        return subprocess.CompletedProcess(argv, code, json.dumps(status).encode(), b"")

    def run_profile(self):
        return self.subject.run(self.work, self.out, self.context, self.env, invoke=self.invoke)

    def terminal(self):
        path = self.out / "summary/manifest.json"
        self.assertTrue(path.is_file())
        self.assertLessEqual(path.stat().st_size, 8192)
        return json.loads(path.read_bytes())

    def test_denied_admission_launches_no_install_or_native_test_child(self):
        self.admission = "denied"
        self.assertNotEqual(self.run_profile(), 0)
        self.assertEqual(len(self.invoke.call_args_list), 1)
        argv = list(map(str, self.invoke.call_args.args[0]))
        self.assertEqual(argv[3], "check")
        self.assertNotIn("run", argv)
        self.assertFalse((self.out / "reports/runtime.json").exists())
        self.assertFalse((self.out / "reports/tests.json").exists())
        self.assertEqual(self.terminal()["status"], "denied")

    def test_wrong_source_or_marker_rejects_before_admission_and_install(self):
        original = deepcopy(self.context)
        variants = [
            {**original, "repository": "unreviewed/repository"},
            {**original, "runner_environment": "self-hosted"},
            {**original, "run_attempt": "2"},
            {**original, "event_name": "workflow_dispatch"},
            {**original, "parents": ["e" * 40]},
            {**original, "github_sha": "e" * 40},
            {**original, "ref": "refs/heads/main"},
            {**original, "message": "Unreviewed execution"},
            {**original, "changes": ["M\t" + WORKFLOW_PATH, "M\texperiments/unreviewed.py"]},
            {**original, "event": {**original["event"], "created": False}},
            {**original, "event": {**original["event"], "forced": True}},
        ]
        for i, context in enumerate(variants):
            with self.subTest(variant=i):
                self.context = context
                self.out = self.work / (".tools/rejected-" + str(i))
                self.invoke.reset_mock()
                self.assertNotEqual(self.run_profile(), 0)
                self.invoke.assert_not_called()
                self.assertEqual(self.terminal()["status"], "rejected")

    def test_fixed_input_or_workflow_drift_rejects_before_install(self):
        for name in ("experiments/mechanical_r2_pv_fork_mount_native_071.py", POLICY_PATH,
                     "configs/mechanical-r2/cad-requirements-lock.txt", WORKFLOW_PATH):
            path = self.work / name
            saved = path.read_bytes()
            with self.subTest(path=name):
                path.write_bytes(saved + b"\n# unreviewed drift\n")
                self.out = self.work / (".tools/drift-" + str(len(self.invoke.call_args_list)) + "-" + path.name)
                self.invoke.reset_mock()
                self.assertNotEqual(self.run_profile(), 0)
                self.invoke.assert_not_called()
                self.assertEqual(self.terminal()["status"], "rejected")
            path.write_bytes(saved)

    def test_wrong_runtime_or_package_pin_blocks_native_test_phase(self):
        originals = deepcopy(self.runtime)
        variants = []
        for key, value in (("python", "3.12.3"), ("lock_sha256", "0" * 64)):
            variants.append({**deepcopy(originals), key: value})
        wrong_pins = deepcopy(originals)
        wrong_pins["pins"]["build123d"] = "0.12.0"
        variants.append(wrong_pins)
        missing_pin = deepcopy(originals)
        missing_pin["pins"].pop(next(iter(missing_pin["pins"])))
        variants.append(missing_pin)
        wrong_threads = deepcopy(originals)
        wrong_threads["threads"]["OMP_NUM_THREADS"] = "8"
        variants.append(wrong_threads)
        for i, runtime in enumerate(variants):
            with self.subTest(variant=i):
                self.runtime = runtime
                self.out = self.work / (".tools/runtime-" + str(i))
                self.runtime["toolchain_path"] = str(self.out / "toolchain")
                self.runtime["runtime_identity"]["prefix"] = str(self.out / "toolchain/venv")
                self.invoke.reset_mock()
                self.assertNotEqual(self.run_profile(), 0)
                self.assertEqual(len(self.invoke.call_args_list), 2)
                self.assertFalse((self.out / "reports/tests.json").exists())
                self.assertEqual(self.terminal()["status"], "failed")

    def test_exact_ten_results_use_two_fresh_guarded_phases_and_preserve_source_identity(self):
        self.assertEqual(self.run_profile(), 0)
        calls = self.invoke.call_args_list
        self.assertEqual([str(call.args[0][3]) for call in calls], ["check", "run", "check", "run"])
        for call in calls:
            argv = list(map(str, call.args[0]))
            self.assertEqual(argv[2], str(self.work / LAUNCHER_PATH))
            self.assertEqual(argv[argv.index("--policy") + 1], str(self.work / POLICY_PATH))
            self.assertEqual(argv[argv.index("--workspace") + 1], str(self.work))
            self.assertNotIn("--state-root", argv)
            self.assertEqual(call.kwargs["env"]["XDG_STATE_HOME"], self.env["XDG_STATE_HOME"])
            self.assertEqual(call.kwargs["env"]["RUNNER_TOOL_CACHE"], self.env["RUNNER_TOOL_CACHE"])
        runs = [list(map(str, call.args[0])) for call in calls if str(call.args[0][3]) == "run"]
        self.assertIn("install", runs[0])
        self.assertIn("tests", runs[1])
        child = runs[1][runs[1].index("--") + 1:]
        self.assertEqual(child[0], str(self.out / "toolchain/venv/bin/python"))
        self.assertIn("-s", child)
        self.assertIn("-B", child)
        self.assertEqual(calls[-1].kwargs["env"]["PV071_NATIVE_SOURCE_CLOSURE"], str(self.work / CLOSURE_PATH))
        self.assertIn("--child-timeout", runs[1])
        self.assertEqual(runs[1][runs[1].index("--child-timeout") + 1], "240")
        self.assertTrue(all(call.kwargs["env"]["PV071_REQUIRE_NATIVE"] == "1" for call in calls))
        terminal = self.terminal()
        self.assertEqual(terminal["status"], "passed")
        self.assertEqual(terminal["producer"], PRODUCER)
        self.assertEqual(terminal["execution"], EXECUTION)
        self.assertEqual(terminal["producer_tree"], PRODUCER_TREE)
        self.assertEqual(terminal["execution_tree"], EXECUTION_TREE)
        self.assertFalse(terminal["eligible_target_fit"])
        for key, relative in (("tests", "reports/tests.json"), ("runtime", "reports/runtime.json")):
            ref = terminal["reports"][key]
            self.assertEqual(ref["path"], relative)
            self.assertEqual(ref["sha256"], sha(self.out / relative))
            self.assertEqual(ref["bytes"], (self.out / relative).stat().st_size)

    def test_result_set_requires_exact_ten_unique_successes_and_zero_skips(self):
        report = passing_results()
        self.assertIsNone(self.subject.validate_results(report, producer=PRODUCER, execution=EXECUTION))
        for mutation in ("skip", "failure", "error", "missing", "duplicate", "unknown", "expected-failure", "wrong-source", "optional-native"):
            changed = deepcopy(report)
            if mutation == "skip":
                changed["skipped"] = [[EXPECTED_IDS[0], "unavailable binding"]]
                changed["success_ids"].pop(0)
            elif mutation in ("failure", "error"):
                changed["failures" if mutation == "failure" else "errors"] = [[EXPECTED_IDS[0], "actual trace"]]
            elif mutation == "missing":
                changed["started_ids"].pop()
                changed["tests_run"] = 9
            elif mutation == "duplicate":
                changed["success_ids"][-1] = changed["success_ids"][0]
            elif mutation == "unknown":
                changed["selected_ids"][-1] = "unregistered.native.test"
            elif mutation == "expected-failure":
                changed["expected_failures"] = [[EXPECTED_IDS[0], "not a passing native control"]]
            elif mutation == "wrong-source":
                changed["producer"] = "e" * 40
            else:
                changed["require_native"] = False
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.subject.validate_results(changed, producer=PRODUCER, execution=EXECUTION)

    def test_failed_native_output_stays_full_and_terminal_only_references_reports(self):
        self.test_exit = 1
        trace = "Synthetic full failure detail\n" * 600
        self.results.update(status="failed", failures=[[EXPECTED_IDS[0], trace]], was_successful=False)
        self.results["success_ids"].pop(0)
        self.log = b"Synthetic stdout before failure\n" + trace.encode()
        self.assertNotEqual(self.run_profile(), 0)
        self.assertEqual(len(self.invoke.call_args_list), 4)
        self.assertEqual((self.out / "logs/native-tests.log").read_bytes(), self.log)
        preserved = json.loads((self.out / "reports/tests.json").read_bytes())
        self.assertEqual(preserved["failures"][0][1], trace)
        terminal = self.terminal()
        self.assertEqual(terminal["status"], "failed")
        self.assertNotIn(trace, json.dumps(terminal))
        self.assertEqual(terminal["reports"]["tests"]["sha256"], sha(self.out / "reports/tests.json"))
        self.assertFalse(terminal["eligible_target_fit"])

    def test_reaped_child_timeout_preserves_partial_report_and_does_not_retry(self):
        self.test_exit = 1
        self.results.update(status="timed_out", tests_run=3, started_ids=EXPECTED_IDS[:3],
                            success_ids=EXPECTED_IDS[:2], was_successful=False,
                            termination={"child_timeout_seconds": 240, "reaped": True})
        self.log = b"Synthetic native progress before the observed child timeout\n"
        self.assertNotEqual(self.run_profile(), 0)
        self.assertEqual(len(self.invoke.call_args_list), 4)
        self.assertEqual((self.out / "logs/native-tests.log").read_bytes(), self.log)
        preserved = json.loads((self.out / "reports/tests.json").read_bytes())
        self.assertEqual(preserved["started_ids"], EXPECTED_IDS[:3])
        self.assertTrue(preserved["termination"]["reaped"])
        terminal = self.terminal()
        self.assertEqual(terminal["status"], "failed")
        self.assertFalse(terminal["eligible_target_fit"])


if __name__ == "__main__":
    unittest.main()
