"""Yörünge araç ekranları: Masaüstü, Tanılama, Onarım, Önizleme."""
import unittest

from tests.test_yorunge_shell import NODE, run_node
from ui.yorunge.app_js import APPLICATION_JS
from ui.yorunge.js_tools import JAVASCRIPT as TOOLS_JS


class StaticRuleTests(unittest.TestCase):
    def test_screens_registered(self):
        for key in ("desktop", "inspect", "repair", "preview"):
            self.assertIn("SpeS.register('%s'" % key, APPLICATION_JS)

    def test_no_html_injection(self):
        self.assertNotIn("innerHTML", TOOLS_JS)
        self.assertNotIn("srcdoc", TOOLS_JS)

    def test_preview_frame_is_sandboxed_without_same_origin(self):
        self.assertIn("sandbox", TOOLS_JS)
        self.assertNotIn("allow-same-origin", TOOLS_JS)

    def test_operator_and_task_stop_are_separate(self):
        self.assertIn("call('desktop_operator_stop'", TOOLS_JS)
        self.assertIn("call('desktop_task_stop', [", TOOLS_JS)


@unittest.skipUnless(NODE, "node gerekli")
class ToolBehaviourTests(unittest.TestCase):
    def test_window_change_cuts_input(self):
        r = run_node("""const scan=[{handle:11,title:'A',pid:5},{handle:12,title:'B',pid:6}];
          return [SpeS.targetStillValid(11, scan), SpeS.targetStillValid(13, scan), SpeS.targetStillValid('', scan)];""")
        self.assertEqual(r, [True, False, False])

    def test_scope_binding_requires_host_identities(self):
        r = run_node("""const ok={id:'j1',chat_task:{task_id:'t1',state:'awaiting_permission',conversation_id:'c1',
              pending_permission:{request_id:'r1',generation:2,effect:'read_logs'}}};
          const wrongConv=SpeS.scopeBinding(ok,'c2');
          const badGen=SpeS.scopeBinding({...ok,chat_task:{...ok.chat_task,pending_permission:{request_id:'r1',generation:-1,effect:'x'}}},'c1');
          const b=SpeS.scopeBinding(ok,'c1');
          return [b, wrongConv, badGen, Object.isFrozen(b)];""")
        self.assertEqual(r[0], {"taskId": "t1", "requestId": "r1", "generation": 2, "effect": "read_logs",
                                "conversationId": "c1", "jobId": "j1"})
        self.assertEqual(r[1:], [None, None, True])

    def test_failed_test_never_shown_as_pass(self):
        r = run_node("return ['verified','backed_up','unchanged',undefined].map(s=>SpeS.repairVerdict({state:s}).tone);")
        self.assertEqual(r, ["yes", "no", "", "no"])

    def test_preview_generation_cancelled_on_chat_change(self):
        r = run_node("""const g=SpeS.previewGate(); const a=g.next('c1'); const b=g.next('c1');
          return [g.current(a,'c1'), g.current(b,'c1'), g.current(b,'c2')];""")
        self.assertEqual(r, [False, True, False])

    def test_image_preview_accepts_only_raster_types(self):
        r = run_node("return ['image/png','image/jpeg','image/svg+xml','text/html'].map(m=>SpeS.safeImage({mime:m,data:'QQ=='}));")
        self.assertEqual(r, ["data:image/png;base64,QQ==", "data:image/jpeg;base64,QQ==", None, None])


if __name__ == "__main__":
    unittest.main()
