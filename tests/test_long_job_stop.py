"""14 Dec 2026: the chat's Stop (and the phone's) ended only the long job's current turn.

Live finding (Ali, Şafak Koşucusu deneme): pressing Durdur while an 8-hour job ran cancelled the
writer's turn, the job counted it as a failed attempt and sent the next turn at once, so the
work never ended. The user's Stop is final: the job, its running turn and its auto-resume end.

Every wait here waits for the real condition (a thread that ended, a turn that started); no
fixed sleep stands in for "the work finished", and nothing writes a lock file.
"""
from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.agent_chat import AgentChatService
from core.long_job import JobLedger, resumable

DEADLINE = 20.0


class UserStopEndsTheLongJobTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.project = base / "proj"
        self.project.mkdir()
        env = patch.dict(os.environ, {"SPES_JOBS_HOME": str(base / "jobs")})
        env.start()
        self.addCleanup(env.stop)
        for item in (patch("core.long_job.baseline_checkpoint", return_value={"status": "snapshot", "ref": "b"}),
                     patch("core.long_job.milestone_checkpoint", return_value={"status": "snapshot", "ref": "m"}),
                     patch("core.long_job.keep_awake"),
                     patch("core.agent_limits.snapshot", return_value={})):
            item.start()
            self.addCleanup(item.stop)
        service = Mock()
        service.projects.selected.return_value = {"id": "fixture"}
        service.projects.get.return_value = {"id": "fixture", "path": str(self.project)}
        service._writer_status.return_value = {}
        service.pending_writer_runs.return_value = []
        service.get_run.return_value = {"status": "cancelled", "process_exit_confirmed": True}
        service.cancel.return_value = {"status": "cancelled", "process_exit_confirmed": True}
        self.chat = AgentChatService(service, base / "chat.json")
        self.addCleanup(self.chat._diagnostics.close)
        # One agent selected, so the milestone is an ordinary single-agent turn.
        self.cid = self.chat.store.create("Şafak Koşucusu", agent="codex", project_id="fixture",
                                          space="work")["id"]
        self.turns = []
        self.turn_started = threading.Event()
        self.release = threading.Event()
        self.addCleanup(self.release.set)

        def step(cid, mid, agent, prompt, project, write, confirm, full=False):
            # The agent CLI "runs" until SpeS cancels its turn (or the test ends).
            self.turns.append(mid)
            self.turn_started.set()
            end = time.monotonic() + DEADLINE
            while not self.chat._is_turn_cancelled(mid) and not self.release.is_set():
                if time.monotonic() > end:
                    break
                self.release.wait(0.01)
            if self.chat._is_turn_cancelled(mid):
                return
            self.chat._publish_run_update(cid, mid, "Tamam.", {"status": "completed", "agent": agent})
            self.chat._finish_turn(mid, "completed")

        self.chat._run_chat_step = step

    def start_job(self, **extra):
        ledger = JobLedger.create({"goal": "Şafak Koşucusu oyunu", "hours": 8, "auto_resume": True,
                                   "conversation_id": self.cid, "project_path": str(self.project),
                                   "milestones": [{"title": "Oyun döngüsü", "acceptance": "koşucu zıplar"},
                                                  {"title": "Skor", "acceptance": "skor görünür"}], **extra})
        job = self.chat._make_job(ledger)
        self.chat._jobs()[ledger.data["id"]] = job
        job.start()
        return job

    def wait_thread_end(self, job):
        job.thread.join(DEADLINE)
        self.assertFalse(job.thread.is_alive(), "the job thread was still working after Stop")

    def test_chat_stop_ends_the_job_and_starts_no_new_turn(self):
        job = self.start_job()
        self.assertTrue(self.turn_started.wait(DEADLINE), "the milestone turn never started")
        self.assertEqual(len(self.turns), 1)

        result = self.chat.cancel_active(end_jobs=True)  # the chat's stop button / the phone

        # The job's own wait may cancel the turn first; either way the Stop has its receipt.
        self.assertIn("stop_receipt", result)
        self.assertEqual(result["stopped_jobs"], [job.ledger.data["id"]])
        self.wait_thread_end(job)
        self.assertEqual(len(self.turns), 1, "Stop was taken as a failed attempt and a new turn started")
        saved = JobLedger.load(job.ledger.path).data
        self.assertTrue(saved["stopped"])
        self.assertEqual(saved["status"], "stopped")
        # The cancelled turn was not counted against the milestone and it is not left "running".
        self.assertEqual(saved["milestones"][0]["status"], "pending")
        self.assertEqual(self.chat._active_turn["status"], "cancelled")
        # Auto-resume never brings a stopped job back after a restart.
        self.assertEqual(resumable(JobLedger.load(job.ledger.path), time.time()), "")
        self.assertIsNone(self.chat._active_job_in(self.cid))

    def test_typed_stop_words_in_the_job_conversation_end_the_job(self):
        for text in ("Görevi durdur", "Durdurun", "stop", "dur, devam etme"):
            with self.subTest(text=text):
                self.turn_started.clear()
                self.turns.clear()
                job = self.start_job()
                self.assertTrue(self.turn_started.wait(DEADLINE))
                self.chat.send_message(text, conversation_id=self.cid)
                self.wait_thread_end(job)
                self.assertEqual(len(self.turns), 1, f"{text!r} was taken as a note")
                self.assertEqual(JobLedger.load(job.ledger.path).data["status"], "stopped")

    def test_typed_stop_reaches_a_job_still_taking_its_first_backup(self):
        backing_up, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def slow_baseline(ledger):
            backing_up.set()
            release.wait(DEADLINE)
            return {"status": "snapshot", "ref": "b"}

        with patch("core.long_job.baseline_checkpoint", side_effect=slow_baseline):
            job = self.start_job()
            self.assertTrue(backing_up.wait(DEADLINE))
            self.assertEqual(job.ledger.data["status"], "created")
            self.chat.send_message("Durdur", conversation_id=self.cid)
            release.set()
            self.wait_thread_end(job)
        self.assertEqual(self.turns, [])
        self.assertEqual(JobLedger.load(job.ledger.path).data["status"], "stopped")

    def test_stop_between_turns_ends_a_job_waiting_for_a_limit(self):
        # All three agents at their limit: the job sleeps until the reset with no turn running.
        reset = time.time() + 3600
        full = {agent: {"state": "full", "resets_at": reset} for agent in ("claude", "codex", "antigravity")}
        with patch("core.agent_limits.snapshot", return_value=full):
            job = self.start_job()
            end = time.monotonic() + DEADLINE
            while job.ledger.data["status"] != "waiting_limit" and time.monotonic() < end:
                job.wake.wait(0.01)
            self.assertEqual(job.ledger.data["status"], "waiting_limit")
            result = self.chat.cancel_active(end_jobs=True)
        self.assertEqual(result["stopped_jobs"], [job.ledger.data["id"]])
        self.wait_thread_end(job)
        self.assertEqual(self.turns, [])
        self.assertEqual(JobLedger.load(job.ledger.path).data["status"], "stopped")

    def test_closing_spes_still_leaves_the_job_resumable(self):
        job = self.start_job()
        self.assertTrue(self.turn_started.wait(DEADLINE))
        self.chat.close(job_join_timeout=DEADLINE)
        self.wait_thread_end(job)
        saved = JobLedger.load(job.ledger.path).data
        self.assertFalse(saved.get("stopped"))
        self.assertEqual(len(self.turns), 1)

    def test_a_paused_job_is_not_ended_by_a_stop_for_running_work(self):
        job = self.start_job()
        self.assertTrue(self.turn_started.wait(DEADLINE))
        job.pause()
        self.chat.cancel_active()  # an internal cancel (not the user's Stop) leaves jobs alone
        end = time.monotonic() + DEADLINE
        while job.ledger.data["status"] != "paused" and time.monotonic() < end:
            job.wake.wait(0.01)
        self.assertEqual(job.ledger.data["status"], "paused")
        result = self.chat.cancel_active(end_jobs=True)
        self.assertEqual(result.get("stopped_jobs"), [])
        self.assertFalse(JobLedger.load(job.ledger.path).data.get("stopped"))
        job.stop()
        self.wait_thread_end(job)


if __name__ == "__main__":
    unittest.main()
