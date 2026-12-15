"""Finding a file and acting on it runs in the background, not on the screen (live 15 Dec).

Asked to find a file and do something with it, the agents took over the desktop and clicked
through folders one by one. Such a request now goes to the chat writer with a note that says to
search from the terminal; asking for File Explorer, clicks or a window still starts a desktop task.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.desktop_task_ui import FILE_WORK_NOTE, desktop_intent, file_work_note
from core.job_intent import file_job_request

FILE_JOBS = (
    "Masaüstündeki rapor.pdf dosyasını bul ve Belgeler klasörüne taşı",
    "İndirilenler klasöründe fatura geçen dosyayı bul, adını değiştir",
    "bilgisayarımda notlar.txt dosyasını bulup içindeki tarihleri düzelt",
    "C diskinde proje.docx nerede, bul ve aç",
    "eski_yedek.zip dosyasını bul ve sil",
    "Belgeler klasöründeki tüm Excel dosyalarını ara ve listele",
    "Masaüstündeki fotoğrafları Resimler klasörüne kopyala",
)

SCREEN_ASKS = (
    "Dosya Gezgini'ni aç ve İndirilenler klasörünü göster",
    "Masaüstündeki dosyaları tıklayarak bul",
    "Bilgisayarımın kontrolünü al ve rapor.pdf dosyasını bul",
    "Explorer'da Belgeler klasörünü aç",
    "Chrome'u aç",
    "Spotify'da şarkı ara",
    "Steam'de oyunu ara ve başlat",
)


class FileJobRequestTests(unittest.TestCase):
    def test_file_jobs_are_background_work(self):
        for text in FILE_JOBS:
            with self.subTest(text=text):
                self.assertTrue(file_job_request(text))
                self.assertIsNone(desktop_intent(text))

    def test_screen_asks_stay_desktop_tasks(self):
        for text in SCREEN_ASKS:
            with self.subTest(text=text):
                self.assertFalse(file_job_request(text))
                self.assertEqual(desktop_intent(text), "task")

    def test_not_file_jobs(self):
        for text in ("Merhaba, nasılsın?", "Bana bir hesap makinesi uygulaması yap",
                     "Chrome'u aç", "Bunu yapma"):
            with self.subTest(text=text):
                self.assertFalse(file_job_request(text))
                self.assertEqual(file_work_note(text), "")


class FileWorkNoteTests(unittest.TestCase):
    def test_note_only_for_file_jobs(self):
        self.assertEqual(file_work_note(FILE_JOBS[0]), FILE_WORK_NOTE)
        self.assertIn("Get-ChildItem", FILE_WORK_NOTE)
        self.assertIn("Dosya Gezgini", FILE_WORK_NOTE)
        self.assertEqual(file_work_note(SCREEN_ASKS[0]), "")

    def test_the_writer_prompt_carries_the_note(self):
        from core.agent_chat import AgentChatService
        with tempfile.TemporaryDirectory() as directory:
            chat = AgentChatService(MagicMock(), Path(directory) / "conversations.json")
            cid = chat.store.get_active()["id"]
            chat.store.append_message(cid, "user", FILE_JOBS[0])
            self.assertIn(FILE_WORK_NOTE, chat._communication_prompt(cid, "istem"))
            chat.store.append_message(cid, "user", "Teşekkürler, harika oldu")
            self.assertNotIn(FILE_WORK_NOTE, chat._communication_prompt(cid, "istem"))


class FileJobRoutingTests(unittest.TestCase):
    def test_the_main_chat_sends_a_file_job_to_the_chat_not_to_natural_start(self):
        try:
            import gui
        except ImportError as exc:  # pywebview is a GUI dependency
            self.skipTest(str(exc))
        api = gui.Api()
        with patch.object(api, "natural_start", side_effect=AssertionError("desktop task started")), \
                patch.object(gui, "ipc_send", return_value={"status": "ok", "data": {}}):
            result = api.coordination_route(FILE_JOBS[0], "c", "p", {}, "full")
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["data"]["handled"])
        self.assertIsNone(api._desktop_agents)


if __name__ == "__main__":
    unittest.main()
