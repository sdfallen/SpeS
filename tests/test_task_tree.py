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


if __name__ == "__main__":
    unittest.main()
