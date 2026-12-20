"""Bir uzun iş kullanıcının verebileceği dosya eksikse denemeleri yakmaz; bekler ve sorar (20 Ara)."""
import subprocess
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.attachments import AttachmentStore
from core.long_job import JobLedger, milestone_prompt, user_question
from tests import test_long_job, test_long_job_chat

ASK = "Çizim yok.\n\nKULLANICI GEREKLİ: Kavşak çizimini DXF olarak ekle"


class MarkerTests(unittest.TestCase):
    def test_only_the_last_line_alone_asks(self):
        self.assertEqual(user_question(ASK), "Kavşak çizimini DXF olarak ekle")
        self.assertEqual(user_question("**KULLANICI GEREKLİ: X**"), "X")
        for text in ("", None, "KULLANICI GEREKLİ:", "KULLANICI GEREKLİ: X\nAma yaptım.", "Bitti. KULLANICI GEREKLİ: X"):
            self.assertEqual(user_question(text), "", text)


class AskLoopTests(test_long_job.LongJobTests):
    def test_the_job_waits_without_counting_and_gives_the_time_back(self):
        calls = []

        def run(ledger, milestone, writer, stop):
            calls.append(milestone["id"])
            return {"status": "completed", **({"ask_user": "çizimi ekle"} if len(calls) == 1 else {})}
        job, ledger, notes = self.job(run)
        deadline = ledger.data["deadline"]
        job.start()
        for _ in range(200):
            if notes:
                break
            time.sleep(0.02)
        self.assertEqual((ledger.data["status"], calls), ("paused", ["m1"]))
        self.assertEqual([(m["status"], m["attempts"]) for m in ledger.data["milestones"]], [("pending", 0)] * 2)
        self.assertTrue(any("çizimi ekle" in n for n in notes))
        self.clock.now += 5 * 3600  # longer than the job's own two hours
        job.answered()
        self.assertEqual(ledger.data["deadline"], deadline + 5 * 3600)
        job.resume()
        job.thread.join(5)
        self.assertEqual((ledger.data["status"], calls), ("done", ["m1", "m1", "m2"]))


class AskChatTests(test_long_job_chat.LongJobChatTests):
    def wait(self, test):
        for _ in range(300):
            if test():
                return
            time.sleep(0.02)
        self.fail("zaman aşımı")

    def test_a_file_sent_to_the_waiting_job_reaches_the_project_and_the_work_goes_on(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        store = AttachmentStore(Path(self.tmp.name) / "att")
        chat = test_long_job_chat.FakeChat(self.project, replies=[
            ("completed", ASK, "claude"), ("completed", "Bitti", "claude"), ("completed", "KABUL: EVET", "codex"),
            ("completed", "KABUL: EVET", "codex")])
        chat.attachments = store
        root = Path(self.tmp.name) / "jobs2"
        with patch.dict("os.environ", {"SPES_JOBS_HOME": str(root)}), patch("core.long_job_chat.POLL_SECONDS", 0.02):
            job = chat._make_job(JobLedger.create({
                "goal": "Kavşak", "project_path": str(self.project), "conversation_id": "c1", "hours": 1,
                "milestones": [{"title": "Çizim", "acceptance": "tamam"}]}, root=root))
            chat._jobs()[job.ledger.data["id"]] = job
            job.start()
            self.wait(lambda: any("İş bekliyor" in m["content"] for m in chat.store.get()["messages"]))
            store.add("c1", "kavsak.dxf", b"0")
            chat._job_conversation_message(chat.store.get(), "al bakalım", job)
            job.thread.join(10)
        self.assertEqual(job.ledger.data["status"], "done")
        self.assertTrue((self.project / "spes-ekler" / "kavsak.dxf").is_file())
        self.assertIn("kavsak.dxf", chat.sent[1]["text"])
        self.assertIn("al bakalım", chat.sent[1]["text"])
        status = subprocess.run(["git", "-C", str(self.project), "status", "--porcelain"], capture_output=True, text=True)
        self.assertNotIn("spes-ekler", status.stdout)

    def test_the_plan_already_sees_files_from_earlier_messages(self):
        store = AttachmentStore(Path(self.tmp.name) / "att")
        store.add("c1", "kavsak.dxf", b"0")
        store.take("c1")
        prompts = []

        class Planner(test_long_job_chat.FakeChat):
            def _team_header(self, agent): return ""
            def _set_turn_progress(self, *a, **k): return True
            def _is_turn_cancelled(self, msg_id): return bool(prompts)  # the plan itself is not tested here
            def _team_say(self, cid, msg_id, agent, prompt, project_id, **k):
                prompts.append(prompt)
                return ""
        chat = Planner(self.project, replies=[])
        chat.attachments = store
        chat._run_job_plan("c1", "m0", {"text": "kavşağı tasarlayın"}, "p1")
        self.assertIn("spes-ekler/ klasöründe", prompts[0])
        self.assertIn("kavsak.dxf", prompts[0])
        self.assertTrue((self.project / "spes-ekler" / "kavsak.dxf").is_file())

    def test_the_writer_is_told_how_to_ask(self):
        ledger = JobLedger.create({"goal": "X", "project_path": str(self.project), "hours": 1,
                                   "milestones": [{"title": "a", "acceptance": "b"}]}, root=Path(self.tmp.name) / "j3")
        self.assertIn("KULLANICI GEREKLİ:", milestone_prompt(ledger, ledger.data["milestones"][0], "claude"))


if __name__ == "__main__":
    unittest.main()
