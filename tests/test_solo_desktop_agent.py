"""Ekip off: only the chosen agent works a desktop task (live 14 Dec 2026).

Ali chose Eos with team mode (Ekip) off; Fides and Fatum still wrote in the chat, because a
desktop task always launched the other agent as collaborator and Fatum as orchestrator.
"""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from core.desktop_broker import DesktopBroker
from core.desktop_task_ui import solo_desktop_agent
from core.natural_desktop import SOLO_NOTE, NaturalDesktopTask
from tests.test_chat_coordination import MODELS
from tests.test_desktop_broker import FakeBackend


class Runtime:
    TERMINAL = {"completed", "failed", "cancelled"}
    executable = "test-runtime.exe"

    def __init__(self):
        self.started = []

    def probe(self):
        return {"ready": True}

    def start(self, prompt, workspace, **opts):
        self.started.append((prompt, workspace, opts))
        return {"id": "run%d" % len(self.started), "status": "running"}

    def get(self, rid):
        return {"id": rid, "status": "running"}

    def cancel(self, rid):
        pass


class SoloAgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        backend = FakeBackend()
        self.broker = DesktopBroker(backend)
        self.desktop = SimpleNamespace(broker=self.broker, windows=backend.windows)
        self.codex, self.gemini, self.claude = Runtime(), Runtime(), Runtime()
        squad = Mock(initialized=True)
        squad.create_task.return_value = {"id": "task"}
        squad.receive.return_value = []
        self.task = NaturalDesktopTask(
            self.desktop, lambda *a: None,
            factories={"codex": lambda: self.codex, "antigravity": lambda: self.gemini, "claude": lambda: self.claude},
            squad_factory=lambda p: squad, evidence_root=self.root / "evidence")
        self.overlay = patch("core.natural_desktop.overlay_manager")
        self.overlay.start()

    def tearDown(self):
        self.task.stop()
        self.overlay.stop()
        self.temp.cleanup()

    def start(self, text, **kwargs):
        with patch("core.natural_desktop.subprocess.run", return_value=SimpleNamespace(returncode=0)), \
                patch("core.natural_desktop.ensure_antigravity_tool_grants"), \
                patch("core.natural_desktop.write_operator_hooks"):
            return self.task.start(text, {"path": str(self.root)}, "chat", MODELS, **kwargs)

    def test_the_chosen_agent_works_alone(self):
        self.start("Gemini, Not Defteri'ni aç ve merhaba yaz", solo_operator="antigravity")
        self.assertEqual(len(self.gemini.started), 1)
        self.assertEqual(self.codex.started, [])
        self.assertEqual(self.claude.started, [])
        self.assertEqual(self.task.job["roles"]["operator"], "antigravity")
        self.assertIsNone(self.task.job["roles"]["observer"])
        self.assertIsNone(self.task.job["orchestrator"])
        self.assertIn(SOLO_NOTE, self.gemini.started[0][0])
        self.assertIn("INPUT OPERATOR", self.gemini.started[0][0])

    def test_a_solo_task_needs_only_the_chosen_model(self):
        self.start("Codex, Notepad aç", solo_operator="codex")
        self.assertEqual(set(self.task.job["models"]), {"codex"})
        self.assertEqual(len(self.codex.started), 1)
        self.assertEqual(self.gemini.started, [])

    def test_without_solo_the_team_still_runs(self):
        self.start("Codex test uygulamasını incele. Gemini logları kontrol et.")
        self.assertEqual(len(self.codex.started), 1)
        self.assertEqual(len(self.gemini.started), 1)
        self.assertEqual(len(self.claude.started), 1)
        self.assertNotIn(SOLO_NOTE, self.codex.started[0][0])

    def test_fatum_cannot_be_a_solo_operator(self):
        with self.assertRaises(ValueError):
            self.start("Notepad aç", solo_operator="claude")


class SoloChoiceTests(unittest.TestCase):
    def test_one_chosen_agent_is_solo_unless_the_message_names_another(self):
        self.assertEqual(solo_desktop_agent("antigravity", "Hesap makinesini aç"), "antigravity")
        self.assertEqual(solo_desktop_agent("codex", "Notepad aç"), "codex")
        self.assertIsNone(solo_desktop_agent("antigravity", "Gemini ekranı kullansın, Codex logları izlesin"))
        self.assertIsNone(solo_desktop_agent("codex", "Codex aç, Fides yazsın, Eos baksın"))
        self.assertIsNone(solo_desktop_agent("collaboration", "Notepad aç"))
        self.assertIsNone(solo_desktop_agent("claude", "Notepad aç"))
        self.assertIsNone(solo_desktop_agent(None, "Notepad aç"))

    def test_the_main_chat_starts_a_solo_task_for_a_chosen_agent(self):
        try:
            import gui
        except ImportError as exc:  # pywebview is a GUI dependency
            self.skipTest(str(exc))
        api = gui.Api()
        natural = MagicMock()
        natural.start.return_value = {"active": True}
        state = {"status": "ok", "data": {"projects": [{"id": "p", "path": "x"}],
                                          "active_conversation": {"id": "c", "agent": "antigravity", "messages": []}}}
        api._services = MagicMock()
        api._services.start_natural.return_value = natural
        api._services.peek.return_value = None
        with patch.object(gui, "ipc_send", return_value=state), \
                patch.object(api, "_desktop_service", return_value=MagicMock()), \
                patch.object(api, "_chat_log_emitter", return_value=lambda *a: None):
            result = api.natural_start("Hesap makinesini aç", "c", "p", MODELS, "full")
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(natural.start.call_args.kwargs.get("solo_operator"), "antigravity")
        state["data"]["active_conversation"]["agent"] = "collaboration"
        with patch.object(gui, "ipc_send", return_value=state), \
                patch.object(api, "_desktop_service", return_value=MagicMock()), \
                patch.object(api, "_chat_log_emitter", return_value=lambda *a: None):
            api.natural_start("Hesap makinesini aç", "c", "p", MODELS, "full")
        self.assertNotIn("solo_operator", natural.start.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
