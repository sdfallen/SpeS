"""Second PC, 15 Dec: Fides and Eos each showed one placeholder model.

The default project points at C:\\SquadPilot. On a new computer that folder does not
exist, the whole agent status failed on it, and the UI never got the model lists.
"""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.antigravity_runtime import AntigravityRuntime
from core.multi_agent_service import MultiAgentService


class MissingProjectFolderTests(unittest.TestCase):
    def make(self, folder):
        service = MultiAgentService(projects=[{"id": "squad-pilot", "name": "Squad Pilot",
                                               "path": str(Path(folder) / "SquadPilot")}],
                                    project_store=str(Path(folder) / "projects.json"))
        service.codex.probe = lambda force=False: {"ready": True}
        service._antigravity_status = lambda now: {"ready": True}
        service.list_models = lambda force=False: {"codex": {"models": [{"id": "a"}, {"id": "b"}]},
                                                    "antigravity": {"models": [{"id": "c"}]}}
        return service

    def test_status_still_carries_the_models(self):
        with tempfile.TemporaryDirectory() as folder:
            status = self.make(folder).status()
        self.assertEqual([m["id"] for m in status["models"]["codex"]["models"]], ["a", "b"])
        self.assertEqual(status["agents"], [])
        self.assertIn("Proje klasörü bu bilgisayarda yok", status["error"])
        self.assertFalse(status["squad"]["ready"])

    def test_an_existing_folder_still_reads_squad(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "SquadPilot").mkdir()
            service = self.make(folder)
            with patch.object(service, "_squad_snapshot",
                              return_value=({"ready": True}, ["agent"], [], [], "")) as snapshot:
                status = service.status()
        snapshot.assert_called_once()
        self.assertEqual((status["agents"], status["error"]), (["agent"], ""))


class EmptyModelListTests(unittest.TestCase):
    def setUp(self):
        AntigravityRuntime._SHARED_MODELS_CACHE.clear()
        self.addCleanup(AntigravityRuntime._SHARED_MODELS_CACHE.clear)
        with patch.object(AntigravityRuntime, "_find_executable", return_value="C:/agy.exe"):
            self.runtime = AntigravityRuntime()

    def test_an_empty_list_is_asked_again_soon(self):
        answers = [{"returncode": 1, "stdout": "", "stderr": "not signed in"},
                   {"returncode": 0, "stdout": "gemini-a\tGemini A\ngemini-b\tGemini B\n", "stderr": ""}]
        with patch.object(self.runtime, "_probe", side_effect=answers) as probe:
            self.assertEqual(self.runtime.list_models()["models"], [])
            self.runtime._models_cache_at -= AntigravityRuntime.EMPTY_MODELS_TTL + 1
            AntigravityRuntime._SHARED_MODELS_CACHE.clear()
            models = self.runtime.list_models()["models"]
        self.assertEqual([m["id"] for m in models], ["gemini-a", "gemini-b"])
        self.assertEqual(probe.call_count, 2)

    def test_a_full_list_is_kept_for_the_normal_time(self):
        answer = {"returncode": 0, "stdout": "gemini-a\tGemini A\n", "stderr": ""}
        with patch.object(self.runtime, "_probe", return_value=answer) as probe:
            self.runtime.list_models()
            self.runtime._models_cache_at -= AntigravityRuntime.EMPTY_MODELS_TTL + 1
            self.runtime.list_models()
        self.assertEqual(probe.call_count, 1)


if __name__ == "__main__":
    unittest.main()
