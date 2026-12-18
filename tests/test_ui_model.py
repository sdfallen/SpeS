"""Ekip ve iş görünüm modeli (Node ile, DOM'suz)."""
import re
import unittest

from tests.test_ui_shell import NODE, run_node



def task(id_, status, **extra):
    return {"id": id_, "title": "Görev " + id_, "status": status, "attempts": 1, "parent": None,
            "owner": None, "writer": None, "permission": "project", **extra}


def model(conv=None, job=None):
    conv = {"id": "c1", "team_version": 3, **(conv or {})}
    jobs = [{"id": "j1", "conversation_id": "c1", "status": "running", "goal": "Oyun", "writer": None,
             "detached": [], "pending_detach": [], "deliveries": [], "events": [], **(job or {})}]
    return run_node("return SpeS.treeModel(%s, %s);" % (
        __import__("json").dumps({"active_conversation": conv}), __import__("json").dumps(jobs)))


@unittest.skipUnless(NODE, "node gerekli")
class TreeModelTests(unittest.TestCase):
    def test_reported_without_host_proof_is_not_verified(self):
        m = model(job={"milestones": [task("m1", "done", verified=False, evidence="yok"),
                                      task("m2", "done", verified=True, evidence="denetim"),
                                      task("m3", "done", verified=True, evidence="test")]})
        labels = [t["label"] for t in m["tasks"]]
        self.assertEqual(labels, ["Rapor geldi", "Rapor geldi", "Doğrulandı"])
        self.assertEqual(m["counts"], {"verified": 1, "total": 3})

    def test_no_leader_disables_spawn(self):
        m = model(conv={"team_lead": None, "team_passive": ["claude"]})
        self.assertIsNone(m["leader"])
        self.assertFalse(m["canSpawn"])
        default = model()
        self.assertEqual(default["leader"], "claude")  # anahtar yoksa store gibi ilk ajan

    def test_detached_member_open_task_is_unassigned(self):
        m = model(conv={"team_passive": ["codex"]},
                  job={"detached": ["codex"], "milestones": [task("m1", "running", writer="codex")]})
        self.assertEqual(m["tasks"][0]["label"], "Atanmadı")
        fides = m["members"][0]
        self.assertEqual((fides["agent"], fides["attached"], fides["free"], fides["state"]),
                         ("codex", False, True, "Serbest"))

    def test_leaving_writer_stays_attached_until_safe_end(self):
        m = model(conv={"team_passive": ["antigravity"]},
                  job={"writer": "antigravity", "pending_detach": ["antigravity"],
                       "milestones": [task("m1", "running", writer="antigravity")]})
        eos = m["members"][1]
        self.assertEqual((eos["free"], eos["pending"], eos["state"]), (False, "leave", "Yazı bitiyor"))

    def test_children_follow_parent_and_missing_parent_is_marked(self):
        m = model(job={"milestones": [task("m1", "pending"), task("m2", "pending"),
                                      task("m3", "pending", parent="m1"), task("m4", "pending", parent="yok")]})
        self.assertEqual([t["id"] for t in m["tasks"]], ["m1", "m3", "m2", "m4"])
        self.assertEqual(m["tasks"][1]["depth"], 1)
        self.assertIn("üst bağ okunamadı", m["tasks"][3]["proof"])

    def test_cycle_does_not_invent_a_tree(self):
        m = model(job={"milestones": [task("a", "pending", parent="b"), task("b", "pending", parent="a")]})
        self.assertEqual(sorted(t["id"] for t in m["tasks"]), ["a", "b"])
        self.assertTrue(all(t["orphan"] for t in m["tasks"]))

    def test_other_conversation_job_is_not_shown(self):
        out = run_node("return SpeS.treeModel({active_conversation:{id:'c1'}},"
                       "[{id:'j9',conversation_id:'c2',status:'running',milestones:[]}]).job;")
        self.assertIsNone(out)



@unittest.skipUnless(NODE, "node gerekli")
class JobTitleTests(unittest.TestCase):
    """Uzun iş tarifleri listeyi kaplamasın: başlık ilk cümle, en fazla 90 karakter."""

    def title(self, goal):
        return run_node("return SpeS.jobTitle(%s);" % __import__("json").dumps(goal))

    def test_first_sentence_only(self):
        self.assertEqual(self.title("Bir 2D platform oyunu yap. Adı Şafak Koşucusu. Motor pygame."),
                         "Bir 2D platform oyunu yap.")

    def test_long_sentence_is_cut_with_ellipsis(self):
        out = self.title("a" * 300)
        self.assertEqual(len(out), 90)
        self.assertTrue(out.endswith("…"))

    def test_short_and_empty(self):
        self.assertEqual(self.title("Gece modunu ekle"), "Gece modunu ekle")
        self.assertEqual(self.title(None), "")

if __name__ == "__main__":
    unittest.main()
