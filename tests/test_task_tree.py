import json
import tempfile
import unittest
from pathlib import Path

from core.long_job import JobLedger, LEDGER_SCHEMA, migrate_ledger


class LedgerV2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.project = self.root / "game"
        self.project.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def spec(self, **extra):
        return {"goal": "Oyun", "project_path": str(self.project), "hours": 2,
                "milestones": [{"title": "İskelet", "acceptance": "Açılıyor"},
                               {"title": "Menü", "acceptance": "Ok tuşları"}], **extra}

    def v1_file(self, **milestone_extra):
        """A ledger exactly as v1 code wrote it: no schema, no tree fields."""
        data = {"id": "20261201-100000-abcdef", "goal": "Oyun", "project_path": str(self.project),
                "permission_level": "full", "status": "running", "stopped": False, "writer": "claude",
                "limited": {}, "decisions": [], "events": [], "deadline": 2e9, "created_at": 1e9,
                "milestones": [
                    {"id": "m1", "title": "İskelet", "acceptance": "a", "status": "done", "attempts": 1,
                     "crashes": 0, "writer": "claude", "commit": "abc", "checkpoint": None, "last_failure": "",
                     "history": [], **milestone_extra},
                    {"id": "m2", "title": "Menü", "acceptance": "b", "status": "running", "attempts": 1,
                     "crashes": 0, "writer": "claude", "commit": None, "checkpoint": None, "last_failure": "",
                     "history": []}]}
        path = self.root / "jobs" / data["id"] / "ledger.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def test_new_ledger_is_v2_with_root_tasks(self):
        ledger = JobLedger.create(self.spec(permission_level="project"), root=self.root / "jobs")
        self.assertEqual(ledger.data["schema"], LEDGER_SCHEMA)
        self.assertEqual(LEDGER_SCHEMA, 2)
        first = ledger.data["milestones"][0]
        self.assertEqual((first["parent"], first["owner"], first["permission"], first["source_head"]),
                         (None, None, "project", None))

    def test_full_job_gives_full_root_tasks(self):
        ledger = JobLedger.create(self.spec(permission_level="full"), root=self.root / "jobs")
        self.assertEqual({m["permission"] for m in ledger.data["milestones"]}, {"full"})

    def test_v1_ledger_migrates_once_and_keeps_status(self):
        path = self.v1_file()
        first = JobLedger.load(path).data
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        second = JobLedger.load(path).data
        self.assertEqual(first, second)
        self.assertEqual(on_disk["schema"], 2)
        self.assertEqual([m["status"] for m in first["milestones"]], ["done", "running"])
        self.assertEqual([m["permission"] for m in first["milestones"]], ["full", "full"])
        self.assertEqual([m["parent"] for m in first["milestones"]], [None, None])

    def test_migrate_reports_change_only_once(self):
        data = json.loads(self.v1_file().read_text(encoding="utf-8"))
        self.assertTrue(migrate_ledger(data))
        self.assertFalse(migrate_ledger(data))

    def test_corrupt_permission_in_ledger_becomes_read_only(self):
        ledger = JobLedger.load(self.v1_file(permission="admin"))
        self.assertEqual(ledger.data["milestones"][0]["permission"], "read-only")

    def test_public_shows_tree_fields(self):
        ledger = JobLedger.create(self.spec(), root=self.root / "jobs")
        self.assertTrue({"parent", "owner", "permission"} <= set(ledger.public()["milestones"][0]))


class AddTaskTests(LedgerV2Tests):
    def job(self, *, limits=None, **spec):
        from contextlib import nullcontext
        from core.long_job import LongJob
        ledger = JobLedger.create(self.spec(**spec), root=self.root / "jobs")
        return LongJob(ledger, run_milestone=lambda *a: {"status": "completed"},
                       limits=limits or (lambda: {}), awake=nullcontext,
                       snapshot=lambda: {}, changed=lambda a, b: [], dirty=lambda: {})

    def test_child_gets_parent_and_narrowed_permission(self):
        job = self.job(permission_level="full")
        task = job.add_task("m1", "Testleri oku", "Rapor var", owner="codex", permission="read-only")
        self.assertEqual((task["id"], task["parent"], task["permission"], task["owner"], task["status"]),
                         ("m3", "m1", "read-only", "codex", "pending"))
        self.assertIn(task, job.ledger.data["milestones"])
        self.assertTrue(job.wake.is_set())

    def test_child_inherits_parent_permission(self):
        job = self.job(permission_level="project")
        self.assertEqual(job.add_task("m1", "X", "Y", owner="claude")["permission"], "project")

    def test_escalation_is_refused_before_anything_runs(self):
        from core.task_policy import TaskPolicyError
        job = self.job(permission_level="project")
        with self.assertRaises(TaskPolicyError):
            job.add_task("m1", "Komut çalıştır", "Y", owner="codex", permission="full")
        self.assertEqual(len(job.ledger.data["milestones"]), 2)
        self.assertIn("Alt görev reddedildi (escalation_denied)", job.ledger.data["events"][-1]["text"])

    def test_worker_cannot_spawn_and_outside_target_is_refused(self):
        from core.task_policy import TaskPolicyError
        job = self.job()
        for kwargs, reason in (({"role": "worker"}, "not_lead"),
                               ({"target": str(self.root / "baska")}, "outside_scope"),
                               ({"owner": "grok"}, "unknown_agent")):
            with self.assertRaises(TaskPolicyError) as caught:
                job.add_task("m1", "X", "Y", **{"owner": "codex", **kwargs})
            self.assertEqual(caught.exception.reason, reason)
        self.assertEqual(len(job.ledger.data["milestones"]), 2)

    def test_add_task_refuses_closed_parent_missing_parent_and_stopped_job(self):
        from core.long_job import JobError
        job = self.job()
        job.ledger.data["milestones"][0]["status"] = "done"
        job.ledger.data["milestones"][1]["status"] = "skipped"
        for parent in ("m1", "m2", "m9"):
            with self.assertRaises(JobError):
                job.add_task(parent, "X", "Y", owner="codex")
        job.ledger.data["milestones"][0]["status"] = "pending"
        job.ledger.data["stopped"] = True
        with self.assertRaises(JobError):
            job.add_task("m1", "X", "Y", owner="codex")

    def test_owned_task_waits_for_its_owner(self):
        job = self.job(limits=lambda: {"codex": {"state": "full", "resets_at": 2e9}})
        writer, wake_at = job.pick_writer("codex")
        self.assertIsNone(writer)
        self.assertEqual(wake_at, 2e9)
        self.assertEqual(job.pick_writer()[0], "claude")

    def test_loop_hands_an_owned_task_to_its_owner(self):
        seen = []
        job = self.job()
        job.run_milestone = lambda ledger, milestone, writer, stop: seen.append((milestone["id"], writer)) or {
            "status": "completed"}
        job.verify = lambda stop: {"ok": True, "summary": "ok"}
        job.checkpoint = lambda: {"status": "snapshot", "ref": "cp"}
        job.baseline = lambda: {"status": "snapshot", "ref": "base"}
        job.commit = lambda files, message: None
        job.ledger.data["milestones"][0]["owner"] = "antigravity"
        job.ledger.data["git_branch"] = None
        job.run()
        self.assertEqual(seen[0], ("m1", "antigravity"))
        self.assertEqual(seen[1][0], "m2")


class ReadOnlyTaskRunTests(unittest.TestCase):
    def test_permission_of_the_task_reaches_the_turn(self):
        import threading
        from tests.test_long_job_chat import FakeChat
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        project = Path(tmp.name)
        sent = {}
        for level, expect in (("read-only", (False, False, False)), ("project", (True, True, False)),
                              ("full", (True, True, True))):
            chat = FakeChat(project, replies=[("completed", "Tamam.", "claude")])
            chat.sent = []
            ledger = JobLedger.create({"goal": "g", "project_path": str(project), "hours": 1,
                                       "conversation_id": "c1", "permission_level": "full",
                                       "milestones": [{"title": "t", "acceptance": "a"}]},
                                      root=project / "jobs")
            milestone = ledger.data["milestones"][0]
            milestone["permission"] = level
            chat._job_run_milestone(ledger, milestone, "claude", threading.Event())
            first = chat.sent[0]
            sent[level] = (first["write"], first["confirm"], first["full"])
            self.assertEqual(sent[level], expect, level)


class SourceHeadTests(LedgerV2Tests):
    def test_run_records_source_head(self):
        import subprocess
        from contextlib import nullcontext
        from core.long_job import LongJob
        run = lambda *a: subprocess.run(["git", *a], cwd=self.project, capture_output=True, text=True, check=True)
        run("init", "-q")
        (self.project / "a.txt").write_text("x", encoding="utf-8")
        run("add", "a.txt")
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
        head = run("rev-parse", "HEAD").stdout.strip()
        ledger = JobLedger.create(self.spec(milestones=[{"title": "t", "acceptance": "a"}]), root=self.root / "jobs")
        job = LongJob(ledger, run_milestone=lambda *a: {"status": "failed", "summary": "x"},
                      verify=lambda stop: {"ok": False}, checkpoint=lambda: {"status": "snapshot", "ref": "cp"},
                      snapshot=lambda: {}, changed=lambda a, b: [], dirty=lambda: {}, awake=nullcontext)
        job._run_one(ledger.data["milestones"][0], "claude")
        self.assertEqual(ledger.data["milestones"][0]["source_head"], head)


if __name__ == "__main__":
    unittest.main()
