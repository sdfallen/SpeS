"""Yörünge iş yönetimi: İş defteri, İstekler, Limitler, Ekip."""
import json
import time
import unittest

from tests.test_ui_shell import NODE, run_node
from ui.app.app_js import APPLICATION_JS
from ui.app.js_work import JAVASCRIPT as WORK_JS


class StaticRuleTests(unittest.TestCase):
    def test_screens_registered(self):
        for key in ("jobs", "inbox", "limits", "team"):
            self.assertIn("SpeS.register('%s'" % key, APPLICATION_JS)

    def test_no_html_injection_and_no_auto_approval(self):
        self.assertNotIn("innerHTML", WORK_JS)
        # Onay yalnız kullanıcının tıklamasıyla: otomatik natural_approve yolu yok.
        self.assertEqual(WORK_JS.count("'natural_approve'"), 1)

    def test_team_dispatch_never_writes(self):
        self.assertIn("call('agent_center_dispatch', [text, '', projectId, false, false", WORK_JS)


@unittest.skipUnless(NODE, "node gerekli")
class ModelEffortTests(unittest.TestCase):
    def test_picker_offers_only_the_models_own_efforts(self):
        out = run_node("var c={efforts:['low','medium','high'],models:[{id:'g-high',efforts:['high']},{id:'x'}]};"
                       "return [SpeS.modelEfforts(c,'g-high'),SpeS.modelEfforts(c,'x'),SpeS.modelEfforts(null,'x')];")
        self.assertEqual(out, [["high"], ["low", "medium", "high"], []])


@unittest.skipUnless(NODE, "node gerekli")
class WorkBehaviourTests(unittest.TestCase):
    def test_job_actions_follow_status(self):
        r = run_node("return ['running','paused','needs_user','waiting_limit','done','stopped']"
                     ".map(s=>SpeS.jobActions({status:s}).join(','));")
        self.assertEqual(r, ["pause,stop,open_folder", "resume,stop,open_folder", "stop,open_folder",
                             "resume,stop,open_folder", "open_folder", "open_folder"])
        self.assertEqual(run_node("return SpeS.jobActions({status:'paused',stopped:true});"), ["open_folder"])

    def test_expired_request_is_not_approval(self):
        now = time.time()
        r = run_node("const now=%s; return [SpeS.approvalView({id:'a',generation:3,expires_at:now-1},now),"
                     "SpeS.approvalView({id:'b',generation:4,expires_at:now+60},now),"
                     "SpeS.approvalView({id:'c',generation:5,expired:true,expires_at:now+60},now),"
                     "SpeS.approvalView(null,now)];" % json.dumps(now))
        self.assertEqual([(x or {}).get("canApprove") for x in r[:3]], [False, True, False])
        self.assertEqual([(x or {}).get("canRefresh") for x in r[:3]], [True, False, True])
        self.assertEqual(r[1]["generation"], 4)
        self.assertIsNone(r[3])

    def test_cleanup_pending_blocks_approval(self):
        r = run_node("return SpeS.approvalView({id:'a',expires_at:Date.now()/1000+60},Date.now()/1000,"
                     "{pause:{cleanup_confirmed:false}});")
        self.assertFalse(r["canApprove"])

    def test_limit_rows_show_remaining_and_unknown(self):
        snap = {"codex": {"state": "warn", "five_hour": 85, "week": 40, "resets_at": 1}, "claude": {"state": "unknown"},
                "antigravity": {"state": "unknown", "source": "unavailable"}}
        r = run_node("return SpeS.limitRows(%s);" % json.dumps(snap))
        self.assertEqual([x["agent"] for x in r], ["codex", "antigravity", "claude"])
        self.assertEqual((r[0]["fiveLeft"], r[0]["weekLeft"]), (15, 60))
        self.assertIsNone(r[1]["fiveLeft"])

    def test_writer_ack_needs_inspection_and_check(self):
        r = run_node("const g=SpeS.recoveryGate(); const a=g.canAck(); g.inspected(true); const b=g.canAck();"
                     "g.checked(true); return [a,b,g.canAck()];")
        self.assertEqual(r, [False, False, True])


if __name__ == "__main__":
    unittest.main()
