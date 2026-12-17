import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path

from core.conversation_store import ConversationStore, StaleTeamError
from core.long_job import JobLedger, LongJob
from core.task_policy import TaskPolicyError


class TeamLeadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ConversationStore(Path(self.tmp.name) / "c.json")
        self.cid = self.store.create("Ekip")["id"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_lead_is_the_first_team_member_and_leads_the_order(self):
        self.assertEqual(self.store.get_team_lead(self.cid), "claude")
        self.assertEqual(self.store.get_team(self.cid), ["claude", "codex", "antigravity"])

    def test_new_lead_goes_first_and_bumps_the_version(self):
        v0 = self.store.team_version(self.cid)
        self.store.set_team_lead(self.cid, "codex", expected_version=v0)
        self.assertEqual(self.store.get_team_lead(self.cid), "codex")
        self.assertEqual(self.store.get_team(self.cid)[0], "codex")
        self.assertEqual(self.store.team_version(self.cid), v0 + 1)
        self.assertEqual(self.store.team_events(self.cid)[-1]["kind"], "lead")

    def test_stale_version_is_refused(self):
        v0 = self.store.team_version(self.cid)
        self.store.set_team_member(self.cid, "codex", False)
        with self.assertRaises(StaleTeamError):
            self.store.set_team_lead(self.cid, "antigravity", expected_version=v0)
        self.assertEqual(self.store.get_team_lead(self.cid), "claude")
        self.assertTrue(issubclass(StaleTeamError, ValueError))

    def test_a_detached_agent_cannot_lead(self):
        self.store.set_team_member(self.cid, "codex", False)
        with self.assertRaises(ValueError):
            self.store.set_team_lead(self.cid, "codex")

    def test_detaching_the_lead_leaves_the_team_without_one(self):
        self.store.set_team_member(self.cid, "claude", False)
        self.assertIsNone(self.store.get_team_lead(self.cid))
        self.assertEqual(self.store.get_team(self.cid), ["codex", "antigravity"])
        kinds = [e["kind"] for e in self.store.team_events(self.cid)]
        self.assertEqual(kinds[-1], "detached")
        self.store.set_team_member(self.cid, "claude", True)   # coming back does not make it lead again
        self.assertIsNone(self.store.get_team_lead(self.cid))
        self.assertEqual(self.store.team_events(self.cid)[-1]["kind"], "joined")

    def test_events_are_bounded(self):
        for i in range(60):
            self.store.set_team_member(self.cid, "codex", i % 2 == 1)
        self.assertEqual(len(self.store.team_events(self.cid)), 50)

    def test_lead_survives_reload(self):
        self.store.set_team_lead(self.cid, "antigravity")
        again = ConversationStore(self.store.path)
        self.assertEqual(again.get_team_lead(self.cid), "antigravity")


class JobMembershipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "p").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def job(self, lead="claude"):
        ledger = JobLedger.create({"goal": "g", "project_path": str(self.root / "p"), "hours": 1,
                                   "milestones": [{"title": "a", "acceptance": "b"}, {"title": "c", "acceptance": "d"}]},
                                  root=self.root / "jobs")
        return LongJob(ledger, run_milestone=lambda *a: {"status": "completed"}, lead=lambda: lead,
                       snapshot=lambda: {}, changed=lambda a, b: [], dirty=lambda: {}, awake=nullcontext)

    def test_no_lead_no_new_sub_task(self):
        job = self.job(lead=None)
        with self.assertRaises(TaskPolicyError) as caught:
            job.add_task("m1", "X", "Y", owner="codex")
        self.assertEqual(caught.exception.reason, "no_lead")
        self.assertEqual(len(job.ledger.data["milestones"]), 2)

    def test_detaching_an_idle_owner_frees_its_tasks(self):
        job = self.job()
        task = job.add_task("m1", "X", "Y", owner="codex")
        self.assertEqual(job.detach_agent("codex"), "done")
        self.assertIsNone(task["owner"])
        self.assertIn("sahipsiz", job.ledger.data["events"][-1]["text"])

    def test_detaching_the_writer_waits_for_the_safe_end(self):
        job = self.job()
        first = job.ledger.data["milestones"][0]
        first.update(status="running", writer="antigravity")
        job.ledger.data["writer"] = "antigravity"
        task = job.add_task("m1", "X", "Y", owner="antigravity")
        self.assertEqual(job.detach_agent("antigravity"), "deferred")
        self.assertEqual(task["owner"], "antigravity")        # not yet
        self.assertEqual(job.ledger.data["pending_detach"], ["antigravity"])
        job.apply_pending_detach()                             # the turn ended safely
        self.assertIsNone(task["owner"])
        self.assertEqual(job.ledger.data["pending_detach"], [])
        self.assertIn("güvenli", " ".join(e["text"] for e in job.ledger.data["events"]))

    def test_stop_cancels_a_pending_detach(self):
        job = self.job()
        job.ledger.data["milestones"][0].update(status="running", writer="codex")
        job.ledger.data["writer"] = "codex"
        job.detach_agent("codex")
        job.stop()
        self.assertEqual(job.ledger.data["pending_detach"], [])

    def test_run_applies_pending_detach_after_the_turn(self):
        job = self.job()
        seen = []

        def run(ledger, milestone, writer, stop):
            seen.append(writer)
            if len(seen) == 1:
                job.detach_agent(writer)   # asked while it writes
            return {"status": "completed"}

        job.run_milestone = run
        job.verify = lambda stop: {"ok": True, "summary": "ok"}
        job.checkpoint = lambda: {"status": "snapshot", "ref": "cp"}
        job.baseline = lambda: {"status": "snapshot", "ref": "b"}
        job.commit = lambda f, m: None
        job.writers = lambda: [a for a in ("claude", "codex") if a not in job.ledger.data.get("detached", [])]
        job.ledger.data["git_branch"] = None
        job.run()
        self.assertEqual(seen, ["claude", "codex"])
        self.assertEqual(job.ledger.data["pending_detach"], [])


class ServiceMembershipTests(JobMembershipTests):
    def service(self, job):
        import threading
        from core.agent_chat import AgentChatService
        chat = object.__new__(AgentChatService)
        chat._lock = threading.RLock()
        chat.store = ConversationStore(self.root / "c.json")
        self.cid = chat.store.create("Ekip")["id"]
        chat._active_job_in = lambda cid: job
        return chat

    def test_detaching_through_the_service_reaches_the_running_job(self):
        job = self.job()
        job.ledger.data["milestones"][0].update(status="running", writer="codex")
        job.ledger.data["writer"] = "codex"
        chat = self.service(job)
        result = chat.set_team_member(self.cid, "codex", False)
        self.assertEqual(result["membership"], "deferred")
        self.assertEqual(result["team"], ["claude", "antigravity"])
        result = chat.set_team_member(self.cid, "codex", True)
        self.assertEqual(result["membership"], "joined")
        self.assertEqual(job.ledger.data["pending_detach"], [])

    def test_lead_change_through_the_service_checks_the_version(self):
        chat = self.service(None)
        version = chat.store.team_version(self.cid)
        result = chat.set_team_lead(self.cid, "antigravity", expected_version=version)
        self.assertEqual((result["lead"], result["team"][0], result["team_version"]),
                         ("antigravity", "antigravity", version + 1))
        with self.assertRaises(ValueError):
            chat.set_team_lead(self.cid, "codex", expected_version=version)


if __name__ == "__main__":
    unittest.main()
