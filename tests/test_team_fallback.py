"""Second PC, 15 Dec: in Birlikte, Fatum (Claude) never answered and nothing said why.

The sign-in screen looked Claude up afresh and said "Hazır", but the agent service had
looked once at start-up, before the CLI was set up, so the team check always failed and
the classic pair answered in silence.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.antigravity_runtime import AntigravityRuntime
from core.claude_runtime import ClaudeRuntime
from tests.test_team_turn import TeamRun, make_chat


class LateInstallTests(unittest.TestCase):
    def tearDown(self):
        ClaudeRuntime._SHARED_PROBE_CACHE.clear()

    def test_claude_set_up_after_start_is_found_by_the_next_check(self):
        with patch.object(ClaudeRuntime, "_find_executable", side_effect=FileNotFoundError("claude CLI henüz kurulu değil")):
            runtime = ClaudeRuntime()
        self.assertIsNone(runtime.executable)
        with tempfile.TemporaryDirectory() as folder:
            exe = str(Path(folder) / "claude.exe")
            answers = {("--version",): {"returncode": 0, "stdout": "2.0", "stderr": ""},
                       ("auth", "status"): {"returncode": 0, "stdout": '{"loggedIn": true, "authMethod": "claude.ai"}', "stderr": ""}}
            with patch.object(ClaudeRuntime, "_find_executable", return_value=exe), \
                    patch.object(ClaudeRuntime, "_probe", side_effect=lambda args, timeout=15: answers[tuple(args)]):
                status = runtime.probe(force=True)
        self.assertEqual(runtime.executable, exe)
        self.assertTrue(status["ready"])

    def test_still_missing_keeps_the_plain_reason(self):
        with patch.object(ClaudeRuntime, "_find_executable", side_effect=FileNotFoundError("claude CLI henüz kurulu değil")):
            runtime = ClaudeRuntime()
            status = runtime.probe(force=True)
        self.assertFalse(status["ready"])
        self.assertIn("henüz kurulu değil", status["error"])

    def test_antigravity_set_up_after_start_is_found_too(self):
        with patch.object(AntigravityRuntime, "_find_executable", side_effect=FileNotFoundError("agy CLI henüz kurulu değil")):
            runtime = AntigravityRuntime()
        with tempfile.TemporaryDirectory() as folder:
            exe = str(Path(folder) / "agy.exe")
            with patch.object(AntigravityRuntime, "_find_executable", return_value=exe), \
                    patch.object(AntigravityRuntime, "_probe",
                                 return_value={"returncode": 1, "stdout": "", "stderr": "login required"}):
                runtime.probe(force=True)
        self.assertEqual(runtime.executable, exe)


class SlowCheckTests(unittest.TestCase):
    def tearDown(self):
        ClaudeRuntime._SHARED_PROBE_CACHE.clear()

    def test_a_timed_out_sign_in_check_is_asked_once_more_with_more_time(self):
        with patch.object(ClaudeRuntime, "_find_executable", return_value="C:/claude.exe"):
            runtime = ClaudeRuntime()
        calls = []

        def probe(args, timeout=15):
            calls.append((tuple(args), timeout))
            if tuple(args) == ("--version",):
                return {"returncode": 0, "stdout": "2.0", "stderr": ""}
            if len(calls) == 2:
                return {"returncode": -1, "stdout": "", "stderr": "timed out after 15 seconds"}
            return {"returncode": 0, "stdout": '{"loggedIn": true}', "stderr": ""}

        with patch.object(ClaudeRuntime, "_probe", side_effect=probe):
            self.assertTrue(runtime.probe(force=True)["ready"])
        self.assertEqual(calls[1:], [(("auth", "status"), 15), (("auth", "status"), 30)])

    def test_a_real_logged_out_answer_is_not_asked_again(self):
        with patch.object(ClaudeRuntime, "_find_executable", return_value="C:/claude.exe"):
            runtime = ClaudeRuntime()
        calls = []

        def probe(args, timeout=15):
            calls.append(tuple(args))
            if tuple(args) == ("--version",):
                return {"returncode": 0, "stdout": "2.0", "stderr": ""}
            return {"returncode": 1, "stdout": '{"loggedIn": false}', "stderr": ""}

        with patch.object(ClaudeRuntime, "_probe", side_effect=probe):
            self.assertFalse(runtime.probe(force=True)["ready"])
        self.assertEqual(calls.count(("auth", "status")), 1)


class FallbackNoteTests(unittest.TestCase):
    def test_the_pair_says_why_fatum_is_not_answering(self):
        with tempfile.TemporaryDirectory() as directory:
            chat = make_chat(directory, claude_ready=False)
            chat.agent_service.claude.probe.return_value = {"ready": False, "error": "claude CLI henüz kurulu değil"}
            run = TeamRun(chat)
            run.run("İkiniz bu yaklaşımı değerlendirin")
            conv = chat.store.get(chat.store.list()[0]["id"]) if hasattr(chat.store, "list") else None
            chat._diagnostics.close()
        self.assertNotIn("claude", {c["agent"] for c in run.calls})
        notes = [m["metadata"]["team_fallback"] for m in (conv or {}).get("messages", [])
                 if (m.get("metadata") or {}).get("team_fallback")]
        self.assertEqual(len(notes), 1)
        self.assertIn("Fatum (Claude) şu an hazır görünmüyor", notes[0])
        self.assertIn("henüz kurulu değil", notes[0])

    def test_a_ready_team_carries_no_note(self):
        with tempfile.TemporaryDirectory() as directory:
            chat = make_chat(directory)
            self.assertTrue(chat._team_ready())
            self.assertEqual(chat._team_fallback_note(), "")
            chat._diagnostics.close()

    def test_a_check_that_throws_still_gives_a_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            chat = make_chat(directory)
            chat.agent_service.claude.probe.side_effect = OSError("erişim engellendi")
            self.assertFalse(chat._team_ready())
            self.assertIn("erişim engellendi", chat._team_fallback_note())
            chat._diagnostics.close()


if __name__ == "__main__":
    unittest.main()
