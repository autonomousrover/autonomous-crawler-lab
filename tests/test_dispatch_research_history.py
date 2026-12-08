import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import dispatch_research_history as history


class ResearchHistoryDispatchTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.evidence = self.root / "evidence"
        self.evidence.mkdir()
        self.sha = "a" * 40

    def test_hydration_pins_docs_and_keeps_both_histories(self):
        docs_sha = "b" * 40
        shallow = iter(("true", "false", "false"))

        def output(cwd, *command):
            if "ls-remote" in command:
                return f"{docs_sha}\trefs/heads/main"
            if "--is-shallow-repository" in command:
                return next(shallow)
            return self.sha if cwd == self.root else docs_sha

        with patch.object(history, "git_output", side_effect=output), \
                patch.object(history, "run") as run:
            history.hydrate(self.root, self.evidence, self.sha)
        commands = [call.args[1:] for call in run.call_args_list]
        self.assertEqual(commands[0][0:2], ("git", "-c"))
        self.assertIn("--unshallow", commands[0])
        self.assertIn(self.sha, commands[0])
        self.assertIn("+refs/heads/*:refs/remotes/origin/*", commands[0])
        self.assertIn("sparse-checkout", commands[1])
        self.assertTrue(any(docs_sha in command and "fetch" in command for command in commands))
        self.assertTrue(any(command[-3:] == ("checkout", "--detach", docs_sha)
                            for command in commands))
        self.assertEqual(json.loads((self.evidence / "sources.json").read_text())["docs_sha"], docs_sha)

    def test_wrong_bootstrap_sha_halts_before_network(self):
        with patch.object(history, "git_output", return_value="b" * 40), \
                patch.object(history, "run") as run, self.assertRaisesRegex(ValueError, "Lab"):
            history.hydrate(self.root, self.evidence, self.sha)
        run.assert_not_called()

    def test_bad_docs_ref_cannot_start_git_fetch_for_docs(self):
        with patch.object(history, "git_output", side_effect=[self.sha, "true", "false", self.sha, "bad"]), \
                patch.object(history, "run") as run, self.assertRaises(ValueError):
            history.hydrate(self.root, self.evidence, self.sha)
        self.assertEqual(run.call_count, 2)
        self.assertFalse((self.evidence / "sources.json").exists())

    def test_admission_denial_records_result_and_never_runs_child(self):
        def dispatch(argv):
            self.assertEqual(argv[0], "check")
            print('{"status":"denied","reasons":["disk"]}')
            return 2

        with self.assertRaisesRegex(RuntimeError, "Admission"):
            history.guard(dispatch, self.root, self.evidence, "hydrate", "run-1", self.sha)
        self.assertEqual(json.loads((self.evidence / "hydrate-admission.json").read_text()),
                         {"status": "denied", "reasons": ["disk"], "launcher_exit": 2})

    def test_failed_child_preserves_checkpoint_log_and_hash(self):
        checkpoint = self.root / "checkpoint.json"
        checkpoint.write_text('{"status":"failed","exit_code":3}')
        (self.root / "output.log").write_text("historical object missing")
        calls = []

        def dispatch(argv):
            calls.append(argv)
            if argv[0] == "check":
                print('{"status":"ready"}')
                return 0
            print(json.dumps({"status": "failed", "checkpoint": str(checkpoint), "exit_code": 3}))
            return 2

        with self.assertRaisesRegex(RuntimeError, "Phase hydrate"):
            history.guard(dispatch, self.root, self.evidence, "hydrate", "run-1", self.sha)
        self.assertEqual(calls[0][1:], calls[1][1:5])
        self.assertNotIn("--state-root", calls[1])
        self.assertEqual((self.evidence / "hydrate-checkpoint.json").read_bytes(),
                         checkpoint.read_bytes())
        self.assertEqual((self.evidence / "hydrate-output.log").read_text(), "historical object missing")
        terminal = json.loads((self.evidence / "hydrate-terminal.json").read_text())
        self.assertEqual((terminal["launcher_exit"], terminal["exit_code"]), (2, 3))
        self.assertEqual(terminal["log_sha256"], history.sha256(self.root / "output.log"))

    def test_historical_unittests_receive_verified_docs_checkout(self):
        docs = self.root / ".reference/autonomous-crawler-docs"
        (self.evidence / "sources.json").write_text(json.dumps({
            "lab_sha": self.sha, "docs_sha": "b" * 40,
        }))
        site = self.root / "research-site"
        site.mkdir()
        (site / "index.html").write_text("generated site")
        with patch.dict(os.environ, {"CRAWLER_DOCS_REPO": "/stale/checkout", "TEST_RUN_MARKER": "kept"}), \
                patch.object(history, "git_output", side_effect=[self.sha, "b" * 40]), \
                patch.object(history.subprocess, "run") as run:
            history.validate(self.root, self.evidence, self.sha)
            self.assertEqual(os.environ["CRAWLER_DOCS_REPO"], "/stale/checkout")
        discovery = [call for call in run.call_args_list if "test_research*.py" in call.args[0]]
        self.assertEqual(len(discovery), 1)
        environment = discovery[0].kwargs["env"]
        self.assertEqual(environment["CRAWLER_DOCS_REPO"], str(docs.resolve()))
        self.assertEqual(environment["TEST_RUN_MARKER"], "kept")
        self.assertEqual(sum(call.args[0][-3:] == ("node", "--test", "tests/test_mechanical_r2_viewer.cjs")
                             for call in run.call_args_list), 1)
        capture = [call for call in run.call_args_list
                   if "test_mechanical_r2_dispatch.py" in call.args[0]]
        self.assertEqual(len(capture), 1, "Capture dispatcher regressions must run in guarded CI")
        self.assertEqual(capture[0].kwargs["env"], environment)
        probe = [call for call in run.call_args_list
                 if "test_mechanical_r2_interface_probe.py" in call.args[0]]
        self.assertEqual(len(probe), 1, "Native inspector contract regressions must run in guarded CI")
        self.assertEqual(probe[0].kwargs["env"], environment)
        controls = [call for call in run.call_args_list
                    if "test_mechanical_r2_probe_controls.py" in call.args[0]]
        self.assertEqual(len(controls), 1)
        self.assertEqual(controls[0].kwargs["env"], environment)
        state = [call for call in run.call_args_list
                 if "test_mechanical_r2_operand_state_probe.py" in call.args[0]]
        self.assertEqual(len(state), 1)
        self.assertEqual(state[0].kwargs["env"], environment)
        owned = [call for call in run.call_args_list
                 if "test_mechanical_r2_owned_controls.py" in call.args[0]]
        self.assertEqual(len(owned), 1)
        self.assertEqual(owned[0].kwargs["env"], environment)
        source_probe = [call for call in run.call_args_list
                        if "test_mechanical_r2_source_probe.py" in call.args[0]]
        self.assertEqual(len(source_probe), 1)
        self.assertEqual(source_probe[0].kwargs["env"], environment)
        pair_local = [call for call in run.call_args_list
                      if "test_mechanical_r2_pair_local_probe.py" in call.args[0]]
        self.assertEqual(len(pair_local), 1)
        self.assertEqual(pair_local[0].kwargs["env"], environment)
        corpus = [call for call in run.call_args_list
                  if "test_mechanical_r2_interface_corpus.py" in call.args[0]]
        self.assertEqual(len(corpus), 1)
        self.assertEqual(corpus[0].kwargs["env"], environment)
        source_positive = [call for call in run.call_args_list
                           if "test_mechanical_r2_source_positive_probe.py" in call.args[0]]
        self.assertEqual(len(source_positive), 1)
        self.assertEqual(source_positive[0].kwargs["env"], environment)
        correction = [call for call in run.call_args_list
                      if any("test_mechanical_r2_material_plan.py" in str(arg)
                             and "test_mechanical_r2_system_docking.py" in str(arg)
                             for arg in call.args[0])]
        self.assertEqual(len(correction), 1, "Both correction suites must run together in guarded CI")
        self.assertEqual(correction[0].kwargs["env"], environment)
        self.assertIn("test_mechanical_r2_gnss_finish_probe.py", str(correction[0].args[0]),
                      "GNSS successor contracts must run before native-probe suites")
        self.assertIn("test_mechanical_r2_pcb8_relief_probe.py", str(correction[0].args[0]),
                      "PCB8 successor contracts must run in the guarded combined suite")
        self.assertIn("test_mechanical_r2_pcb8_topology_069.py", str(correction[0].args[0]),
                      "Retained PCB8 topology contracts must run in the guarded combined suite")
        self.assertIn("test_mechanical_r2_pcb8_local_trim_070.py", str(correction[0].args[0]),
                      "Local trim contracts must run in the guarded combined suite")
        self.assertLess(run.call_args_list.index(correction[0]), run.call_args_list.index(source_positive[0]))
        visual_audit = [call for call in run.call_args_list if "visual-audit" in call.args[0]]
        self.assertEqual(len(visual_audit), 1)
        self.assertEqual(visual_audit[0].kwargs["env"], environment)
        replay_capture = [call for call in run.call_args_list
                          if "tests/test_mechanical_r2_replay_capture.cjs" in call.args[0]]
        self.assertEqual(len(replay_capture), 1)
        self.assertEqual(replay_capture[0].kwargs["env"], environment)
        self.assertLess(run.call_args_list.index(capture[0]),
                        next(i for i, call in enumerate(run.call_args_list)
                             if "scripts/check_research.py" in call.args[0]))

    def test_audit_failure_prevents_build(self):
        (self.evidence / "sources.json").write_text(json.dumps({
            "lab_sha": self.sha, "docs_sha": "b" * 40,
        }))

        def run(cwd, *command, env):
            if "scripts/check_research.py" in command:
                raise subprocess.CalledProcessError(3, command)

        with patch.object(history, "git_output", side_effect=[self.sha, "b" * 40]), \
                patch.object(history, "run", side_effect=run) as command, \
                self.assertRaises(subprocess.CalledProcessError):
            history.validate(self.root, self.evidence, self.sha)
        executed = [call.args[1:] for call in command.call_args_list]
        self.assertIn(("node", "--test", "tests/test_pi_policy_guide.cjs"), executed)
        self.assertFalse(any("build" in call for call in executed))
        self.assertFalse((self.evidence / "site-sha256.json").exists())


if __name__ == "__main__":
    unittest.main()
