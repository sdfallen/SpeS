"""Second PC, 15 Dec: signing in to the CLIs "took forever", Antigravity worst.

A "not signed in" answer was kept for 5 minutes, so a sign-in finished in the CLI
window only showed up in SpeS minutes later; a Claude sign-in window was not even
counted as pending, so its screen was refreshed every 45 s.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.antigravity_runtime import AntigravityRuntime
from core.claude_runtime import ClaudeRuntime
from core.codex_runtime import CodexRuntime
from core.onboarding import OnboardingService

NOT_IN = {"returncode": 1, "stdout": "", "stderr": "authentication required"}
VERSION = {"returncode": 0, "stdout": "1.0", "stderr": ""}


class Process:
    def __init__(self, running=True):
        self.running = running

    def poll(self):
        return None if self.running else 0


class NegativeAnswerTests(unittest.TestCase):
    def setUp(self):
        for cls in (AntigravityRuntime, CodexRuntime, ClaudeRuntime):
            cls._SHARED_PROBE_CACHE.clear()
            self.addCleanup(cls._SHARED_PROBE_CACHE.clear)

    def age(self, runtime, seconds):
        if isinstance(runtime, AntigravityRuntime):
            runtime._probe_cache_at -= seconds
        else:
            at, value = runtime._probe_cache
            runtime._probe_cache = (at - seconds, value)
        for key, (at, value) in list(type(runtime)._SHARED_PROBE_CACHE.items()):
            type(runtime)._SHARED_PROBE_CACHE[key] = (at - seconds, value)

    def check(self, cls, signed_in_answers):
        with patch.object(cls, "_find_executable", return_value="C:/cli.exe"):
            runtime = cls()
        answers = [VERSION, NOT_IN, *signed_in_answers]
        with patch.object(cls, "_probe", side_effect=lambda *a, **k: answers.pop(0)):
            self.assertFalse(runtime.probe()["ready"])
            self.age(runtime, cls.NEGATIVE_PROBE_TTL + 1)
            self.assertTrue(runtime.probe()["ready"])  # not the 5-minute-old "not signed in"
            self.age(runtime, cls.NEGATIVE_PROBE_TTL + 1)
            self.assertTrue(runtime.probe()["ready"])  # "ready" is still kept long: no new CLI call
        self.assertEqual(answers, [])

    def test_antigravity(self):
        self.check(AntigravityRuntime, [VERSION, {"returncode": 0, "stdout": "gemini", "stderr": ""}])

    def test_codex(self):
        self.check(CodexRuntime, [VERSION, {"returncode": 0, "stdout": "Logged in using ChatGPT", "stderr": ""}])

    def test_claude(self):
        self.check(ClaudeRuntime, [VERSION, {"returncode": 0, "stdout": '{"loggedIn": true}', "stderr": ""}])


class OnboardingPendingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        installer = Mock()
        installer.status.return_value = {"codex": {"installed": False, "executable": None},
                                         "gemini": {"installed": True, "executable": "agy.exe"}}
        self.service = OnboardingService(Path(self.temp.name), installer, validate=Mock())
        self.service._load_connections = lambda: {"gemini": {"backend": "agy", "method": "account"}}

    def status(self, claude_ready=False, agy_ready=False):
        claude = Mock(return_value={"installed": True, "ready": claude_ready})
        agy = Mock(return_value={"installed": True, "ready": agy_ready})
        with patch("core.claude_runtime.ClaudeRuntime.__init__", return_value=None), \
                patch("core.claude_runtime.ClaudeRuntime.probe", claude), \
                patch("core.antigravity_runtime.AntigravityRuntime.__init__", return_value=None), \
                patch("core.antigravity_runtime.AntigravityRuntime.probe", agy):
            result = self.service._status()
        return result, claude, agy

    def test_an_open_claude_sign_in_window_is_pending(self):
        self.service.login_processes["claude"] = Process(running=True)
        result, _, _ = self.status()
        self.assertTrue(result["providers"]["claude"]["login_pending"])

    def test_a_just_closed_window_is_checked_afresh_once(self):
        self.service.login_processes["claude"] = Process(running=True)
        self.service.login_processes["gemini"] = Process(running=True)
        self.status()
        self.service.login_processes["claude"].running = False
        self.service.login_processes["gemini"].running = False
        result, claude, agy = self.status(claude_ready=True, agy_ready=True)
        claude.assert_called_once_with(force=True)
        agy.assert_called_once_with(force=True)
        self.assertFalse(result["providers"]["claude"]["login_pending"])
        _, claude, agy = self.status(claude_ready=True, agy_ready=True)
        claude.assert_not_called()  # the onboarding cache answers now; nothing pending
        agy.assert_not_called()


if __name__ == "__main__":
    unittest.main()
