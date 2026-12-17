"""Yörünge tercih ekranları: Ses, Telefon, Hafıza, Beceriler, Güvenlik, Ücretsiz sohbet, Ayarlar."""
import json
import re
import unittest

import gui
from tests.test_yorunge_shell import NODE, run_node
from ui.yorunge.app_js import APPLICATION_JS
from ui.yorunge.js_misc import JAVASCRIPT as MISC_JS


class StaticRuleTests(unittest.TestCase):
    def test_screens_registered(self):
        for key in ("voice", "mobile", "memory", "skills", "guard", "free", "settings"):
            self.assertIn("SpeS.register('%s'" % key, APPLICATION_JS)

    def test_every_screen_has_a_real_view(self):
        keys = re.findall(r"\['([a-z]+)', '[^']+', '[^']+', '[^']+'\]", APPLICATION_JS)
        self.assertIn("tree", keys)
        missing = [k for k in keys if k != "tree"  # iş ağacı kendi işaretlemesiyle çizilir
                   and not re.search(r"SpeS\.register\('%s', \{[^}]*render" % k, APPLICATION_JS)]
        self.assertEqual(missing, [])

    def test_no_html_injection(self):
        self.assertNotIn("innerHTML", MISC_JS)

    def test_free_key_field_is_password(self):
        self.assertIn("type = 'password'", MISC_JS)

    def test_ui_calls_cover_used_bridge(self):
        # Fides functions.md: eski arayüzün kullandığı köprü çağrılarının hepsinin yeni bir sahibi olmalı.
        from ui.yorunge.shell import SHELL_MARKUP
        used = set(re.findall(r"""\b(?:call|write|act|teamWrite)\(\s*['"]([a-z_0-9]+)['"]""", APPLICATION_JS))
        used |= set(re.findall(r'data-win="([a-z_]+)"', SHELL_MARKUP))
        old = set()
        from ui.app_js import APPLICATION_JS as OLD_JS
        old |= set(re.findall(r"\bapi\.([a-z_0-9]+)", OLD_JS))
        old -= {"notion_tool_decide", "health"}  # Notion kaldırıldı; health yerine ping kullanılır
        self.assertEqual(sorted(old - used), [])


@unittest.skipUnless(NODE, "node gerekli")
class MiscBehaviourTests(unittest.TestCase):
    def test_mobile_code_never_in_view(self):
        info = {"local_url": "http://127.0.0.1:8090", "token": "TOKEN-SECRET", "pairing_code": "123456",
                "pairing_expires_in": 60, "tailscale_command": "tailscale serve --bg http://127.0.0.1:8090"}
        r = run_node("return SpeS.mobileView(%s);" % json.dumps(info))
        text = json.dumps(r)
        self.assertNotIn("TOKEN-SECRET", text)
        self.assertNotIn("123456", text)
        self.assertEqual(r["address"], "http://127.0.0.1:8090")

    def test_free_channel_consent_per_channel(self):
        r = run_node("""const calls=[];
          window.pywebview={api:{free_chat:async(a,d)=>{calls.push([a,d]);return {status:'ok',data:{order:[],channels:[]}}}}};
          await SpeS.freeConsent('groq',{send:true}); return calls;""")
        self.assertEqual(r, [["consent", {"channel": "groq", "send": True}]])

    def test_free_key_cleared_after_connect(self):
        r = run_node("""const calls=[];
          window.pywebview={api:{free_chat:async(a,d)=>{calls.push([a,Object.keys(d).sort()]);return {status:'ok',data:{}}}}};
          const input={value:' gsk_abcdefghijklmnop '};
          await SpeS.freeConnect('groq', input, {send:false,backup:false});
          return [input.value, calls, JSON.stringify(SpeS.state).includes('gsk_')];""")
        self.assertEqual(r[0], "")
        self.assertEqual(r[1], [["connect", ["backup", "channel", "key", "send"]]])
        self.assertFalse(r[2])

    def test_guard_actions_only_from_host(self):
        r = run_node("""return [SpeS.alertActions({id:'a',actions:['quarantine','ignore']}),
          SpeS.alertActions({id:'b',actions:['quarantine'],expired:true}), SpeS.alertActions({id:'c'})];""")
        self.assertEqual(r, [[["quarantine", "Karantinaya al"], ["ignore", "Yoksay"]], [], []])


if __name__ == "__main__":
    unittest.main()
