import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path

from core.long_job import JobLedger, LongJob, mark_delivered, milestone_prompt, pending_reports, record_delivery


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / "game"
        self.project.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def job(self, run, milestones=2):
        ledger = JobLedger.create({"goal": "Oyun", "project_path": str(self.project), "hours": 2,
                                   "milestones": [{"title": f"Taş {i}", "acceptance": "ok"}
                                                  for i in range(1, milestones + 1)]},
                                  root=self.root / "jobs")
        ledger.data["git_branch"] = None
        return LongJob(ledger, run_milestone=run, verify=lambda stop: {"ok": True, "summary": "testler geçti"},
                       checkpoint=lambda: {"status": "snapshot", "ref": "cp"},
                       baseline=lambda: {"status": "snapshot", "ref": "base"}, commit=lambda f, m: None,
                       snapshot=lambda: {}, changed=lambda a, b: [], dirty=lambda: {}, awake=nullcontext)

    def test_children_run_before_the_next_root(self):
        order = []
        job = self.job(lambda ledger, m, writer, stop: order.append(m["id"]) or {"status": "completed"})
        job.add_task("m1", "Alt", "ok", owner="codex")
        job.run()
        self.assertEqual(order, ["m1", "m3", "m2"])

    def test_child_done_writes_pending_with_report_and_check_apart(self):
        job = self.job(lambda ledger, m, writer, stop: {"status": "completed", "report": f"rapor {m['id']}"},
                       milestones=1)
        job.add_task("m1", "Alt", "ok", owner="codex")
        job.run()
        [entry] = job.ledger.data["deliveries"]
        self.assertEqual((entry["key"], entry["task"], entry["parent"], entry["attempt"], entry["result"]),
                         ("m2#1", "m2", "m1", 1, "done"))
        self.assertEqual(entry["report"], "rapor m2")
        self.assertEqual(entry["check"], "testler geçti")
        self.assertEqual(entry["status"], "pending")  # nothing ran after it

    def test_report_reaches_next_task_when_parent_done(self):
        seen = {}

        def run(ledger, m, writer, stop):
            seen[m["id"]] = list(m.get("inbox") or [])
            if m["id"] == "m2":
                seen["prompt"] = milestone_prompt(ledger, m, writer)
            return {"status": "completed", "report": f"rapor {m['id']}"}

        job = self.job(run)
        job.add_task("m1", "Alt", "ok", owner="codex")
        job.run()
        self.assertEqual(seen["m3"], [])
        self.assertEqual(seen["m2"], ["m3#1"])
        self.assertIn("ALT GÖREV RAPORLARI", seen["prompt"])
        self.assertIn("rapor m3", seen["prompt"])
        self.assertIn("SpeS denetimi: testler geçti", seen["prompt"])
        entry = job.ledger.data["deliveries"][0]
        self.assertEqual((entry["status"], entry["delivered_to"]), ("delivered", "m2"))
        self.assertEqual(job.ledger.data["milestones"][1].get("inbox"), [])

    def test_unreached_turn_keeps_reports_pending(self):
        calls = []

        def run(ledger, m, writer, stop):
            calls.append(m["id"])
            if m["id"] == "m2" and calls.count("m2") == 1:
                return {"status": "failed", "unavailable": writer}
            return {"status": "completed", "report": "r"}

        job = self.job(run)
        job.add_task("m1", "Alt", "ok", owner="codex")
        job.ledger.data["limited"] = {}
        job.mark_unavailable = lambda agent, seconds=0: 0  # retry at once
        job.run()
        self.assertEqual(calls.count("m2"), 2)
        entry = job.ledger.data["deliveries"][0]
        self.assertEqual(entry["status"], "delivered")

    def test_each_attempt_delivers_once(self):
        job = self.job(lambda *a: {"status": "completed"})
        task = job.add_task("m1", "Alt", "ok", owner="codex")
        task.update(status="done", attempts=1)
        self.assertTrue(record_delivery(job.ledger, task, {"summary": "ok"}, "r"))
        self.assertFalse(record_delivery(job.ledger, task, {"summary": "ok"}, "r"))
        task["attempts"] = 2
        self.assertTrue(record_delivery(job.ledger, task, {"summary": "ok"}, "r2"))
        self.assertEqual([d["key"] for d in job.ledger.data["deliveries"]], ["m3#1", "m3#2"])

    def test_pending_survives_reload(self):
        job = self.job(lambda *a: {"status": "completed"})
        task = job.add_task("m1", "Alt", "ok", owner="codex")
        task.update(status="done", attempts=1)
        job.ledger.data["milestones"][0]["status"] = "done"
        record_delivery(job.ledger, task, {"summary": "ok"}, "r")
        again = JobLedger.load(job.ledger.path)
        nxt = again.data["milestones"][1]
        self.assertEqual([d["key"] for d in pending_reports(again, nxt)], ["m3#1"])
        mark_delivered(again, ["m3#1"], "m2")
        self.assertEqual(pending_reports(JobLedger.load(job.ledger.path), nxt), [])

    def test_open_parent_keeps_its_own_reports(self):
        job = self.job(lambda *a: {"status": "completed"})
        task = job.add_task("m1", "Alt", "ok", owner="codex")
        task.update(status="done", attempts=1)
        record_delivery(job.ledger, task, {"summary": "ok"}, "r")
        m1, m2 = job.ledger.data["milestones"][:2]
        self.assertEqual([d["key"] for d in pending_reports(job.ledger, m1)], ["m3#1"])
        self.assertEqual(pending_reports(job.ledger, m2), [])  # its parent m1 is still open

    def test_long_report_is_cut_to_its_end(self):
        job = self.job(lambda *a: {"status": "completed"})
        task = job.add_task("m1", "Alt", "ok", owner="codex")
        task.update(status="done", attempts=1)
        record_delivery(job.ledger, task, {"summary": "ok"}, "x" * 5000 + "SON")
        self.assertEqual(len(job.ledger.data["deliveries"][0]["report"]), 4000)
        self.assertTrue(job.ledger.data["deliveries"][0]["report"].endswith("SON"))


class RequestOnceTests(unittest.TestCase):
    def service(self):
        import threading
        from core.agent_chat import AgentChatService
        chat = object.__new__(AgentChatService)
        chat._lock = threading.RLock()
        chat.calls = []

        def once(text, **kwargs):
            chat.calls.append(text)
            return {"conversation_id": "c1", "assistant_message": {"id": f"a{len(chat.calls)}", "content": "tamam"}}

        chat._send_message = once
        return chat

    def test_duplicate_request_has_one_effect(self):
        chat = self.service()
        first = chat.send_message("dur", conversation_id="c1", client_request_id="r-1")
        second = chat.send_message("dur", conversation_id="c1", client_request_id="r-1")
        self.assertEqual(chat.calls, ["dur"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(second["assistant_message"], first["assistant_message"])
        self.assertNotIn("duplicate", first)

    def test_without_an_id_every_message_counts(self):
        chat = self.service()
        chat.send_message("dur", conversation_id="c1")
        chat.send_message("dur", conversation_id="c1")
        self.assertEqual(chat.calls, ["dur", "dur"])

    def test_a_failed_request_can_be_retried(self):
        chat = self.service()
        real = chat._send_message
        chat._send_message = lambda text, **kw: (_ for _ in ()).throw(RuntimeError("meşgul"))
        with self.assertRaises(RuntimeError):
            chat.send_message("dur", conversation_id="c1", client_request_id="r-2")
        chat._send_message = real
        chat.send_message("dur", conversation_id="c1", client_request_id="r-2")
        self.assertEqual(chat.calls, ["dur"])

    def test_memory_is_bounded(self):
        from core.agent_chat import REQUEST_MEMORY
        chat = self.service()
        for i in range(REQUEST_MEMORY + 5):
            chat.send_message(f"m{i}", conversation_id="c1", client_request_id=f"r{i}")
        self.assertEqual(len(chat._request_memory), REQUEST_MEMORY)
        chat.send_message("m0", conversation_id="c1", client_request_id="r0")   # forgotten: runs again
        self.assertEqual(chat.calls[-1], "m0")


if __name__ == "__main__":
    unittest.main()


class PublicSnapshotTests(unittest.TestCase):
    """IR-C01: arayüz görev kanıtını ve teslimleri görür; dosya listesi ve ham rapor gövdesi gitmez."""
    setUp, tearDown, job = DeliveryTests.setUp, DeliveryTests.tearDown, DeliveryTests.job

    def test_public_carries_task_proof_fields(self):
        job = self.job(lambda ledger, m, writer, stop: {"status": "completed", "report": "bitti"}, milestones=1)
        job.run()
        [task] = job.ledger.public()["milestones"]
        self.assertEqual(task["status"], "done")
        self.assertIs(task["verified"], True)
        self.assertEqual(task["evidence"], "test")
        self.assertEqual(task["acceptance"], "ok")
        for key in ("source_head", "reviewer", "last_failure"):
            self.assertIn(key, task)
        self.assertNotIn("files", task)
        self.assertNotIn("history", task)

    def test_public_carries_delivery_summary_without_paths(self):
        job = self.job(lambda ledger, m, writer, stop: {"status": "completed", "report": "R" * 5000}, milestones=1)
        job.add_task("m1", "Alt", "ok", owner="codex")
        job.run()
        public = job.ledger.public()
        [entry] = public["deliveries"]
        self.assertEqual((entry["key"], entry["task"], entry["parent"], entry["status"]), ("m2#1", "m2", "m1", "pending"))
        self.assertLessEqual(len(entry["report"]), 600)
        self.assertEqual(entry["check"], "testler geçti")
        self.assertEqual(public["detached"], [])
        self.assertEqual(public["pending_detach"], [])

    def test_last_failure_is_shortened(self):
        job = self.job(lambda ledger, m, writer, stop: {"status": "completed"}, milestones=1)
        job.ledger.data["milestones"][0]["last_failure"] = "x" * 2000
        self.assertLessEqual(len(job.ledger.public()["milestones"][0]["last_failure"]), 300)
