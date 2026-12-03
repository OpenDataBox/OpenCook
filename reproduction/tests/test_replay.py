"""Exercise real edits, failure artifacts, and filesystem preservation."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("edit_replay", ROOT / "run.py")
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def tree_hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cases = self.root / "cases"
        shutil.copytree(ROOT / "cases", self.cases)
        self.output = self.root / "output"
        self.case = self.cases / "sqlite-abs"

    def run_case(self, case_id="sqlite-abs"):
        return replay.run_case(case_id, self.output, self.cases, quiet=True)

    def modify_replay(self, edit):
        path = self.case / "replay.json"
        data = replay.read_json(path)
        edit(data)
        replay.write_json(path, data)
        manifest_path = self.case / "manifest.json"
        manifest = replay.read_json(manifest_path)
        manifest["replay_sha256"] = replay.sha256(path.read_bytes())
        replay.write_json(manifest_path, manifest)

    def test_both_cases_edit_real_files_without_network_or_subprocesses(self):
        before = tree_hashes(self.cases)
        with patch.object(socket, "socket", side_effect=AssertionError("Network forbidden")), \
             patch.object(subprocess, "Popen", side_effect=AssertionError("Subprocess forbidden")):
            for case_id in ("sqlite-abs", "sqlite-sum"):
                self.output = self.root / case_id
                result = self.run_case(case_id)
                self.assertTrue(result["success"])
                self.assertTrue(result["matches_expected_files"])
                self.assertTrue(result["patch_nonempty"])
                self.assertEqual(result["build_status"], "skipped")
                self.assertEqual(result["sql_test_status"], "skipped")
                self.assertEqual(result["llm_api_calls"], 0)
                actual = self.output / "source/src/func.c"
                self.assertNotEqual(actual.read_bytes(),
                                    (self.cases / case_id / "initial/src/func.c").read_bytes())
                self.assertIn("Build and SQL tests were skipped", (self.output / "report.html").read_text())
                self.assertTrue((self.output / "trajectory.json").is_file())
        self.assertEqual(before, tree_hashes(self.cases))

    def test_rerun_refuses_existing_output_and_preserves_all_files(self):
        self.run_case()
        sentinel = self.output / "user-notes.txt"
        sentinel.write_text("keep me")
        before = tree_hashes(self.output)
        with self.assertRaisesRegex(replay.ReplayError, "already exists"):
            self.run_case()
        self.assertEqual(before, tree_hashes(self.output))

    def test_fixture_checksum_failure_creates_no_output(self):
        source = self.case / "initial/src/func.c"
        source.write_bytes(source.read_bytes() + b"tampered")
        with self.assertRaisesRegex(replay.ReplayError, "Initial source checksum"):
            self.run_case()
        self.assertFalse(self.output.exists())

    def test_replay_checksum_failure_creates_no_output(self):
        path = self.case / "replay.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(replay.ReplayError, "Replay checksum"):
            self.run_case()
        self.assertFalse(self.output.exists())

    def test_wrong_expected_hash_writes_failed_result(self):
        path = self.case / "manifest.json"
        data = replay.read_json(path)
        data["files"]["src/func.c"]["expected_sha256"] = "0" * 64
        replay.write_json(path, data)
        result = self.run_case()
        self.assertFalse(result["success"])
        self.assertIn("Final source checksum mismatch", result["error"])
        self.assertFalse(replay.read_json(self.output / "result.json")["success"])
        self.assertTrue((self.output / "report.html").is_file())

    def test_shell_call_is_refused_and_recorded(self):
        self.modify_replay(lambda data: data["turns"][0]["tool_calls"].append(
            {"name": "bash", "arguments": {"command": "never execute this"}}))
        result = self.run_case()
        self.assertFalse(result["success"])
        self.assertIn("Only local editor calls", result["error"])
        self.assertFalse(replay.read_json(self.output / "trajectory.json")["steps"][0]["tool_results"][-1]["success"])

    def test_path_traversal_does_not_touch_external_file(self):
        sentinel = self.root / "sentinel.txt"
        sentinel.write_text("keep me")
        self.modify_replay(lambda data: data["turns"][0]["tool_calls"][0]["arguments"].update(
            path="../../sentinel.txt"))
        self.assertFalse(self.run_case()["success"])
        self.assertEqual(sentinel.read_text(), "keep me")

    def test_missing_edit_anchor_fails_and_preserves_initial_copy(self):
        self.modify_replay(lambda data: data["turns"][1]["tool_calls"][0]["arguments"].update(
            old_str="This text does not exist in the source"))
        result = self.run_case()
        self.assertFalse(result["success"])
        self.assertIn("match exactly once", result["error"])
        self.assertEqual((self.output / "source/src/func.c").read_bytes(),
                         (self.case / "initial/src/func.c").read_bytes())

    def test_symlink_output_parent_is_refused(self):
        target = self.root / "external"
        target.mkdir()
        link = self.root / "link"
        link.symlink_to(target, target_is_directory=True)
        self.output = link / "output"
        with self.assertRaisesRegex(replay.ReplayError, "Symlink"):
            self.run_case()
        self.assertEqual(list(target.iterdir()), [])

    def test_output_inside_fixtures_is_refused(self):
        self.output = self.case / "new-output"
        with self.assertRaisesRegex(replay.ReplayError, "case fixtures"):
            self.run_case()
        self.assertFalse(self.output.exists())

    def test_absolute_and_windows_paths_are_rejected(self):
        for name in ("/tmp/file", "C:/file", "..\\file", "a/../file", "a//file", ".git/config"):
            with self.subTest(name=name), self.assertRaises(replay.ReplayError):
                replay.relative_path(name)

    def test_playback_has_same_edits_and_no_network_or_processes(self):
        plain = self.root / "plain"
        replay.run_case("sqlite-abs", plain, self.cases, quiet=True)
        before = tree_hashes(self.cases)
        stream = io.StringIO()
        with patch("sys.stdout", stream), \
             patch.object(socket, "socket", side_effect=AssertionError("Network forbidden")), \
             patch.object(subprocess, "Popen", side_effect=AssertionError("Subprocess forbidden")), \
             patch.object(replay.time, "sleep") as sleep:
            result = replay.run_case("sqlite-abs", self.output, self.cases,
                                     display=replay.ReplayDisplay(delay=0.25))
        self.assertTrue(result["success"])
        self.assertEqual(before, tree_hashes(self.cases))
        for name in ("source/src/func.c", "implementation.patch", "trajectory.json"):
            self.assertEqual((plain / name).read_bytes(), (self.output / name).read_bytes())
        self.assertEqual(sleep.call_count, len(replay.read_json(self.case / "replay.json")["turns"]))
        text = stream.getvalue()
        self.assertIn("+static void absFunc", text)
        self.assertIn("COMPLETE", text)
        self.assertIn("Build / SQL: SKIPPED", text)
        self.assertNotIn("\033", text)

    def test_step_interrupt_preserves_results_and_stops_suite(self):
        with patch.object(replay, "ROOT", self.root), \
             patch("sys.stdin.isatty", return_value=True), \
             patch("sys.stdout", io.StringIO()), \
             patch("builtins.input", side_effect=["", KeyboardInterrupt]):
            code = replay.main(["--case", "all", "--step", "--output", str(self.output)])
        self.assertEqual(code, 130)
        summary = replay.read_json(self.output / "summary.json")
        self.assertEqual(len(summary), 1)
        self.assertTrue(summary[0]["interrupted"])
        self.assertFalse(summary[0]["success"])
        self.assertFalse((self.output / "sqlite-sum").exists())
        case_output = self.output / "sqlite-abs"
        self.assertEqual((case_output / "source/src/func.c").read_bytes(),
                         (self.case / "initial/src/func.c").read_bytes())
        self.assertTrue((case_output / "report.html").exists())
        self.assertEqual(len(replay.read_json(case_output / "trajectory.json")["steps"]), 1)

    def test_step_eof_at_start_saves_stopped_result(self):
        with patch("sys.stdout", io.StringIO()), patch("builtins.input", side_effect=EOFError):
            result = replay.run_case("sqlite-abs", self.output, self.cases,
                                     display=replay.ReplayDisplay(step=True))
        self.assertTrue(result["interrupted"])
        self.assertFalse(result["success"])
        self.assertFalse(result["patch_nonempty"])
        self.assertTrue((self.output / "result.json").exists())

    def test_playback_reports_real_edit_failure(self):
        self.modify_replay(lambda data: data["turns"][1]["tool_calls"][0]["arguments"].update(
            old_str="not a source anchor"))
        stream = io.StringIO()
        with patch("sys.stdout", stream):
            result = replay.run_case("sqlite-abs", self.output, self.cases,
                                     display=replay.ReplayDisplay(delay=0))
        self.assertFalse(result["success"])
        self.assertIn("FAILED", stream.getvalue())
        self.assertIn("found 0", stream.getvalue())
        self.assertFalse(replay.read_json(self.output / "result.json")["success"])

    def test_invalid_playback_options_create_no_output(self):
        for options in (["--delay", "-1"], ["--delay", "nan"], ["--delay", "inf"], ["--delay", "1e300"],
                        ["--step"], ["--play", "--quiet"], ["--play", "--step"]):
            with self.subTest(options=options), \
                 patch("sys.stdin.isatty", return_value=False), \
                 patch("sys.stderr", io.StringIO()), \
                 self.assertRaises(SystemExit) as raised:
                replay.main([*options, "--output", str(self.output)])
            self.assertEqual(raised.exception.code, 2)
            self.assertFalse(self.output.exists())

    def test_terminal_playback_uses_screen_redraw(self):
        class Terminal(io.StringIO):
            def isatty(self):
                return True
        stream = Terminal()
        with patch("sys.stdout", stream), patch.dict(os.environ, {"TERM": "xterm"}):
            result = replay.run_case("sqlite-abs", self.output, self.cases,
                                     display=replay.ReplayDisplay(delay=0))
        self.assertTrue(result["success"])
        self.assertIn("\033[2J\033[H", stream.getvalue())

    def test_environment_credentials_are_not_copied_to_output(self):
        marker = "test-only-private-credential-must-not-be-exported"
        stream = io.StringIO()
        with patch.dict(os.environ, {"OPENAI_API_KEY": marker, "ANTHROPIC_API_KEY": marker}), \
             patch("sys.stdout", stream):
            result = replay.run_case("sqlite-abs", self.output, self.cases,
                                     display=replay.ReplayDisplay(delay=0))
        self.assertTrue(result["success"])
        self.assertNotIn(marker, stream.getvalue())
        for path in self.output.rglob("*"):
            if path.is_file():
                self.assertNotIn(marker.encode(), path.read_bytes(), str(path.relative_to(self.output)))


if __name__ == "__main__":
    unittest.main()
