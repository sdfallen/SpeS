"""Yörünge iş ağacı: görünüm modeli ve fizik (Node ile, DOM'suz)."""
import re
import unittest

from tests.test_yorunge_shell import NODE, run_node
from ui.yorunge.tokens import TOKENS_CSS

MOTION = {k: float(v) for k, v in re.findall(r"--motion-([A-Za-z]+):\s*([0-9.]+);", TOKENS_CSS)}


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
class OrbitPhysicsTests(unittest.TestCase):
    HARNESS = """
      const P=%s; const frames=[]; let clock=0;
      const el=()=>({classList:{add(){},remove(){},toggle(){}},style:{},offsetWidth:210,offsetHeight:92});
      const members=[{free:false},{free:false},{free:false}];
      let stopped=false, leaves=[];
      const ctx=new Proxy({}, {get:()=>()=>{}, set:()=>true});
      const orbit=SpeS.createOrbit({P, actors:[{el:el()},{el:el()},{el:el()}], ctx,
        measure:()=>({width:1229,height:420,dpr:1,hub:{x:614,y:147},radius:77}), resize(){},
        raf:fn=>{frames.push(fn);return frames.length}, caf(){}, now:()=>clock,
        small:()=>false, quiet:()=>false, light:()=>false, color:()=>'#fff',
        hooks:{member:i=>members[i], stopped:()=>stopped, loading:()=>false, panelOpen:()=>false,
               say(){}, needsConfirm:()=>false, requestLeave:i=>leaves.push(i), requestJoin(){}, openSeat(){},
               closePanel(){}}});
      function pump(max){let n=0;while(frames.length&&n<max){const f=frames.shift();clock+=1000/60;f(clock);n++}return n}
    """ % __import__("json").dumps(MOTION)

    def test_threshold_formula(self):
        r = run_node("const P=%s; return [SpeS.breakThreshold(P,500),SpeS.breakThreshold(P,1229),SpeS.breakThreshold(P,2000)];"
                     % __import__("json").dumps(MOTION))
        self.assertEqual(r, [72, 1229 * 0.078, 110])

    def test_orbit_sleeps_after_settle(self):
        r = run_node(self.HARNESS + """
          orbit.layout(); pump(5);
          const a=orbit.actors[0]; a.vx=900; a.vy=-400; orbit.tick();
          const used=pump(2000);
          return [used<2000, frames.length, Math.round(Math.hypot(a.vx,a.vy))];""")
        self.assertTrue(r[0], "fizik döngüsü durmadı")
        self.assertEqual(r[1], 0)
        self.assertEqual(r[2], 0)

    def test_fast_throw_past_threshold_requests_leave_once(self):
        r = run_node(self.HARNESS + """
          orbit.layout(); pump(5);
          const a=orbit.actors[0]; a.flight=true; a.vx=-3300; a.vy=-900; orbit.tick(); pump(120);
          return leaves;""")
        self.assertEqual(r, [0])

    def test_stop_freezes_orbit(self):
        r = run_node(self.HARNESS + """
          orbit.layout(); const a=orbit.actors[1]; a.vx=800; orbit.tick();
          stopped=true; orbit.freeze(); const before=frames.length; orbit.tick();
          return [orbit.running(), Math.hypot(a.vx,a.vy), frames.length-before];""")
        self.assertEqual(r, [False, 0, 0])

    def test_orbit_constants_read_from_tokens(self):
        from ui.yorunge.js_tree import JAVASCRIPT
        self.assertIn("--motion-", JAVASCRIPT)
        self.assertEqual(sorted(run_node("return SpeS.motionKeys;")), sorted(MOTION))


if __name__ == "__main__":
    unittest.main()
