"""Yörünge kurulum ekranları: İlk açılış, Bağlantılar, Ortam sağlığı, Projeler."""
import json
import unittest

from tests.test_ui_shell import NODE, run_node
from ui.app.app_js import APPLICATION_JS
from ui.app.js_setup import JAVASCRIPT as SETUP_JS


class StaticRuleTests(unittest.TestCase):
    def test_screens_registered(self):
        for key in ("setup", "accounts", "health", "projects"):
            self.assertIn("SpeS.register('%s'" % key, APPLICATION_JS)

    def test_no_html_injection(self):
        self.assertNotIn("innerHTML", SETUP_JS)

    def test_key_field_is_a_password_field(self):
        self.assertIn("type = 'password'", SETUP_JS)
        self.assertIn("autocomplete = 'off'", SETUP_JS)


@unittest.skipUnless(NODE, "node gerekli")
class SetupBehaviourTests(unittest.TestCase):
    def test_api_key_never_echoed_or_kept(self):
        r = run_node("""
          const seen=[];
          window.pywebview={api:{onboarding_begin:async(...a)=>{seen.push(a);return {status:'ok',data:{started:true}}}}};
          const input={value:'  sk-test-1234567890  '};
          const res=await SpeS.submitKey('codex', input);
          return [input.value, seen, JSON.stringify(SpeS.state).includes('sk-test'), res.ok];""")
        self.assertEqual(r[0], "")
        self.assertEqual(r[1], [["key", "codex", "sk-test-1234567890"]])
        self.assertFalse(r[2])
        self.assertTrue(r[3])

    def test_short_key_is_refused_locally(self):
        r = run_node("""
          let called=false;
          window.pywebview={api:{onboarding_begin:async()=>{called=true;return {status:'ok'}}}};
          const input={value:'kısa'};
          const res=await SpeS.submitKey('codex', input);
          return [called, res.ok, input.value];""")
        self.assertEqual(r, [False, False, ""])

    def test_first_health_read_is_not_a_warning(self):
        r = run_node("return [SpeS.healthSummary(null), SpeS.healthSummary({status:'ok',checks:[]}),"
                     "SpeS.healthSummary({checked_at:1,status:'warn',checks:[{id:'git',status:'warn',summary_tr:'Git yok'}]})];")
        self.assertEqual(r[0]["phase"], "empty")
        self.assertEqual(r[1]["phase"], "empty")
        self.assertEqual(r[2]["phase"], "limited")
        self.assertEqual(r[2]["rows"][0]["label"], "Git")

    def test_health_explains_no_project_and_engine_ids(self):
        r = run_node("return [SpeS.healthSummary({status:'ok',checks:[],diagnostics:{refreshing:false}}).text,"
                     "SpeS.healthSummary({status:'warn',checks:[{id:'environment_health',status:'unknown'}],diagnostics:{refreshing:false,error:'zaman aşımı'}}).phase,"
                     "SpeS.healthSummary({checked_at:1,status:'ok',checks:[{id:'codex_cli',status:'ok'},{id:'project_folder',status:'ok'}]}).rows.map(x=>x.label)];")
        self.assertIn("proje seçili değil", r[0])
        self.assertEqual(r[1], "error")
        self.assertEqual(r[2], ["Codex (Fides)", "Proje klasörü"])

    def test_provider_cards_follow_host_flags(self):
        onboarding = {"providers": {
            "codex": {"installed": True, "ready": True, "auth_verified": True},
            "gemini": {"installed": True, "ready": False, "login_pending": True},
            "claude": {"installed": False, "ready": False}}}
        r = run_node("return SpeS.providerCards(%s).map(c=>[c.id,c.name,c.state]);" % json.dumps(onboarding))
        self.assertEqual(r, [["codex", "Fides", "ready"], ["gemini", "Eos", "pending"], ["claude", "Fatum", "not_installed"]])
        unknown = run_node("return SpeS.providerCards(null).map(c=>c.state);")
        self.assertEqual(unknown, ["unknown"] * 3)

    def test_project_remove_requires_current_list(self):
        status = {"conversations": [{"id": "a", "project_id": "p1"}, {"id": "b", "project_id": None},
                                    {"id": "c", "project_id": "p2"}]}
        r = run_node("const s=%s; return [SpeS.projectConversations(s,'p1'),SpeS.projectConversations(s,'squad-pilot')];"
                     % json.dumps(status))
        self.assertEqual(r, [["a"], ["b"]])


if __name__ == "__main__":
    unittest.main()
