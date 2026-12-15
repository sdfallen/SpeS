"""A SpeS run from source builds its own Antigravity guard helper (second PC, 15 Dec).

On a fresh source install build/desktop-helper/SpeSDesktopMCP.exe did not exist, so
every Eos team message failed with "ANTIGRAVITY işlemi tamamlayamadı".
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import source_helper


class Done:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


class SourceHelperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.helper = Path(self.temp.name) / "build" / "desktop-helper" / "SpeSDesktopMCP.exe"
        patches = [patch.object(source_helper, "SOURCE_HELPER", self.helper),
                   patch.object(source_helper, "_failure", "")]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.temp.cleanup)
        self.calls = []

    def fake_pyinstaller(self, command, **kwargs):
        self.calls.append((command, kwargs))
        dist = Path(command[command.index("--distpath") + 1])
        dist.mkdir(parents=True, exist_ok=True)
        (dist / (command[command.index("--name") + 1] + ".exe")).write_bytes(b"MZ")
        return Done()

    def test_packaged_helper_is_used_as_is(self):
        packaged = Path(self.temp.name) / "packaged.exe"
        self.assertEqual(source_helper.guard_helper([str(packaged)], run=self.fake_pyinstaller), packaged)
        self.assertEqual(self.calls, [])

    def test_missing_source_helper_is_built_once_with_installed_pyinstaller(self):
        with patch.object(source_helper, "can_build", return_value=True):
            first = source_helper.guard_helper(["python", "desktop_mcp.py"], run=self.fake_pyinstaller)
            second = source_helper.guard_helper(["python", "desktop_mcp.py"], run=self.fake_pyinstaller)
        self.assertEqual((first, second), (self.helper, self.helper))
        self.assertEqual(len(self.calls), 1)
        command, kwargs = self.calls[0]
        self.assertEqual(command[1:4], ["-B", "-m", "PyInstaller"])
        self.assertIn("--onefile", command)
        self.assertTrue(command[-1].endswith(str(Path("core") / "desktop_mcp.py")))
        self.assertNotIn("pip", " ".join(command))  # builds SpeS's own guard, installs nothing
        self.assertFalse(kwargs["check"])

    def test_without_pyinstaller_the_error_says_the_one_command(self):
        with patch.object(source_helper, "can_build", return_value=False):
            with self.assertRaises(source_helper.HelperMissing) as caught:
                source_helper.guard_helper(["python", "desktop_mcp.py"], run=self.fake_pyinstaller)
        self.assertIn("scripts/build_helper.py", str(caught.exception))
        self.assertIn("PyInstaller", str(caught.exception))
        self.assertEqual(self.calls, [])

    def test_a_failed_build_is_reported_and_not_retried_for_every_message(self):
        failing = lambda command, **kwargs: (self.calls.append(command), Done(1, "", "boom: no compiler"))[1]
        with patch.object(source_helper, "can_build", return_value=True):
            for _ in range(2):
                with self.assertRaises(source_helper.HelperMissing) as caught:
                    source_helper.guard_helper(["python", "desktop_mcp.py"], run=failing)
        self.assertIn("boom: no compiler", str(caught.exception))
        self.assertEqual(len(self.calls), 1)

    def test_hooks_use_the_built_source_helper(self):
        from core.chat_coordination import write_observer_hooks, write_project_read_hooks
        project = Path(self.temp.name) / "project"; project.mkdir()
        with patch.object(source_helper, "can_build", return_value=True), \
                patch.object(source_helper.subprocess, "run", side_effect=self.fake_pyinstaller), \
                patch("core.chat_coordination.mcp_command", return_value=["python", "desktop_mcp.py"]):
            with tempfile.TemporaryDirectory() as work:
                hooks = Path(write_observer_hooks(work))
                self.assertTrue((hooks.parent / "observer-guard.exe").is_file())
            with tempfile.TemporaryDirectory() as work:
                hooks = Path(write_project_read_hooks(work, [project]))
                entry = json.loads(hooks.read_text(encoding="utf-8"))["spes-project-read"]
                self.assertEqual(entry["PreToolUse"][0]["hooks"][0]["command"], r".\read-guard.exe --project-read")
                self.assertTrue((hooks.parent / "read-guard.exe").is_file())
        self.assertEqual(len(self.calls), 1)

    def test_eos_error_reads_as_the_plain_fix(self):
        from core.agent_chat import AgentChatService
        text = AgentChatService._format_error("antigravity", source_helper.HelperMissing(source_helper.missing_message()))
        self.assertTrue(text.startswith("Başarısız. Eos'un (Antigravity) güvenlik yardımcısı"), text)
        self.assertNotIn("işlemi tamamlayamadı", text)

    def test_security_watch_knows_the_source_build(self):
        from core.security_watch import SecurityWatch, _sha256
        self.helper.parent.mkdir(parents=True); self.helper.write_bytes(b"MZ-source")
        with patch.object(SecurityWatch, "_own_hashes", None), \
                patch("core.helper_command.mcp_command", return_value=["python", "desktop_mcp.py"]):
            self.assertIn(_sha256(self.helper), SecurityWatch.own_helper_hashes())

    def test_background_build_only_when_missing_and_buildable(self):
        with patch.object(source_helper, "can_build", return_value=False):
            self.assertIsNone(source_helper.prepare_in_background())
        self.helper.parent.mkdir(parents=True); self.helper.write_bytes(b"MZ")
        with patch.object(source_helper, "can_build", return_value=True):
            self.assertIsNone(source_helper.prepare_in_background())

    def test_never_builds_in_a_package_or_off_windows(self):
        with patch.object(source_helper.sys, "frozen", True, create=True):
            self.assertFalse(source_helper.can_build())
        with patch.object(source_helper.os, "name", "posix"):
            self.assertFalse(source_helper.can_build())


if __name__ == "__main__":
    unittest.main()
