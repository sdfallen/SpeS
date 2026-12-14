"""A program request is background file/terminal work, never a desktop task (live 14 Dec 2026).

Ali asked Eos for a calculator app; the request matched "hesap makine"/"uygulama", became a
desktop task, and Eos opened Notepad and typed the code there for about 5 minutes. A desktop
task's agents get a read-only scratch folder and only screen tools, so they could not write the
program as files. The screen stays for requests that ask for it.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.desktop_task_ui import CODE_WORK_NOTE, code_work_note, desktop_intent, screen_request
from core.job_intent import code_build_request


BUILDS = (
    "Bana basit bir hesap makinesi programı yap.",
    "Eos, bana bir hesap makinesi uygulaması yap",
    "hesap makinesi uygulaması yapar mısın",
    "Eos hesap makinesi yaz",
    "Python ile bir yılan oyunu yap",
    "Basit bir web uygulaması yaz",
    "Bir todo uygulaması geliştir",
    "oyun.py dosyasını yaz",
    "Hesap makinesi uygulaması yap ve aç",
    "Ekran görüntüsü alan bir program yaz",
)
SCREEN = (
    "Hesap makinesini aç",
    "Hesap makinesini aç, 1234 çarpı 56 yap",
    "Not defterini aç ve hesap makinesi kodu yaz",
    "Notepad'e hesap makinesi kodu yaz",
    "Bilgisayarımın kontrolünü al ve hesap makinesi uygulaması yap",
    "VS Code'u açıp hesap makinesi yaz",
    "Steam'den oyunu başlat",
    "Notepad aç",
)


class CodeBuildRequestTests(unittest.TestCase):
    def test_program_requests_are_builds(self):
        for text in BUILDS:
            with self.subTest(text=text):
                self.assertTrue(code_build_request(text))

    def test_questions_withdrawals_and_app_use_are_not_builds(self):
        for text in ("Hesap makinesi nasıl yapılır?", "Hesap makinesi uygulaması yap ama vazgeçtim",
                     "Steam'den oyunu başlat", "Not defterini aç ve merhaba yaz", "Sistem durumunu göster",
                     "Hesap makinesi uygulaması yap, araç kullanmadan"):
            with self.subTest(text=text):
                self.assertFalse(code_build_request(text))


class RoutingTests(unittest.TestCase):
    def test_a_build_never_becomes_a_desktop_task(self):
        for text in BUILDS:
            with self.subTest(text=text):
                self.assertFalse(screen_request(text))
                self.assertIsNone(desktop_intent(text))

    def test_the_screen_stays_for_an_explicit_ask(self):
        for text in SCREEN:
            with self.subTest(text=text):
                self.assertEqual(desktop_intent(text), "task")

    def test_the_main_chat_sends_a_build_to_the_chat_not_to_natural_start(self):
        try:
            import gui
        except ImportError as exc:  # pywebview is a GUI dependency
            self.skipTest(str(exc))
        api = gui.Api()
        with patch.object(api, "natural_start", side_effect=AssertionError("desktop task started")), \
                patch.object(gui, "ipc_send", return_value={"status": "ok", "data": {}}):
            result = api.coordination_route("Eos, bana bir hesap makinesi uygulaması yap", "c", "p", {}, "full")
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["data"]["handled"])
        self.assertEqual(result["data"]["intent"], "task")
        self.assertIsNone(api._desktop_agents)


class PromptTests(unittest.TestCase):
    def test_note_only_for_a_build_without_a_screen_ask(self):
        self.assertEqual(code_work_note("Bana bir hesap makinesi uygulaması yap"), CODE_WORK_NOTE)
        self.assertEqual(code_work_note("Not defterini aç ve hesap makinesi kodu yaz"), "")
        self.assertEqual(code_work_note("Merhaba, nasılsın?"), "")
        self.assertIn("Not Defteri", CODE_WORK_NOTE)
        self.assertIn("terminal", CODE_WORK_NOTE)

    def test_the_writer_prompt_carries_the_note(self):
        from core.agent_chat import AgentChatService
        with tempfile.TemporaryDirectory() as directory:
            chat = AgentChatService(MagicMock(), Path(directory) / "conversations.json")
            cid = chat.store.get_active()["id"]
            chat.store.append_message(cid, "user", "Eos, bana basit bir hesap makinesi programı yap")
            self.assertIn(CODE_WORK_NOTE, chat._communication_prompt(cid, "istem"))
            chat.store.append_message(cid, "user", "Teşekkürler, harika oldu")
            self.assertNotIn(CODE_WORK_NOTE, chat._communication_prompt(cid, "istem"))


if __name__ == "__main__":
    unittest.main()
