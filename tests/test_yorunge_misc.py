"""Yörünge tercih ekranları: Ses, Telefon, Hafıza, Beceriler, Güvenlik, Ücretsiz sohbet, Ayarlar."""
import json
import re
import unittest

import gui
from tests.test_yorunge_shell import NODE, run_node
from ui.yorunge.app_js import APPLICATION_JS
from ui.yorunge.js_misc import JAVASCRIPT as MISC_JS


# Eski arayüzün (silinmeden önceki son sürüm, 2723d74) kullandığı köprü çağrıları; design/functions.md.
OLD_UI_CALLS = frozenset("""
agent_center_cancel agent_center_dispatch agent_center_status agent_limits cancel_request
cancel_task chat_attach_data chat_attach_list chat_attach_pick chat_attach_remove chat_cancel
chat_continue chat_delete chat_delete_project chat_delete_space chat_new chat_open_space chat_poll
chat_prepare_resume chat_response_detail chat_select chat_send chat_set_agent chat_set_model
chat_set_team_member chat_status clear_history close configure_api coordination_route
coordination_status copy_mobile_token desktop_operator_start desktop_operator_status
desktop_operator_stop desktop_operator_windows desktop_task_status desktop_task_stop
diagnostics_apply_repair diagnostics_cancel diagnostics_discard_repair diagnostics_start
diagnostics_status environment_health free_chat get_stats investigation_grant_scope job_control
memory_clear memory_forget memory_list minimize mobile_access natural_approve
natural_refresh_permission natural_status onboarding_auto onboarding_begin onboarding_refresh
onboarding_status open_external panel_read panel_result ping preview_check_url preview_frame_policy
preview_open_window project_pick_add project_remove project_select provider_probe push_to_talk
quick_action repair_plan_clear repair_plan_preview repair_plan_register security_act send_chat
set_compact set_full_access set_safe_mode set_tool_source set_tts_enabled skill_override
skills_list tasks toggle_maximize toggle_wake_word tool_permissions ui_events ui_preferences
ui_set_preference voice_status window_state writer_recovery_acknowledge writer_recovery_inspect
""".split())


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

    def test_creator_signature_is_kept(self):
        self.assertIn("DESIGNED & ENGINEERED BY", MISC_JS)
        self.assertIn("ALI MEHDI", MISC_JS)
        self.assertIn("signature-mark", MISC_JS)

    def test_full_access_explains_the_risk_before_turning_on(self):
        start = MISC_JS.index("unit('Tam Yetki'")
        block = MISC_JS[start:start + 900]
        self.assertIn("Tam Yetki açılsın mı?", block)
        self.assertIn("Windows yönetici yetkisi değildir", block)
        self.assertLess(block.index("SpeS.confirm"), block.index("else apply()"))

    def test_free_key_field_is_password(self):
        self.assertIn("type = 'password'", MISC_JS)

    def test_ui_calls_cover_used_bridge(self):
        # Fides functions.md: eski arayüzün kullandığı köprü çağrılarının hepsinin yeni bir sahibi olmalı.
        from ui.yorunge.shell import SHELL_MARKUP
        used = set(re.findall(r"""\b(?:call|write|act|teamWrite)\(\s*['"]([a-z_0-9]+)['"]""", APPLICATION_JS))
        used |= set(re.findall(r'data-win="([a-z_]+)"', SHELL_MARKUP))
        self.assertEqual(sorted(OLD_UI_CALLS - used), [])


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
