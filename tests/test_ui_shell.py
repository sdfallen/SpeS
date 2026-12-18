"""Yörünge arayüzü, dilim 1: çerçeve, köprü adaptörü ve güvenlik kuralları."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import gui
from ui.app import document
from ui.app.app_js import APPLICATION_JS, SCRIPT_DOCUMENT, SCRIPT_PARTS
from ui.app.shell import SHELL_MARKUP
from ui.app.tokens import TOKENS_CSS

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")

# Kâğıt renkleri (docs/superpowers/specs/2026-12-18-kagit-ui-design.md): açık ve koyu eş.
PAPER = {"bg": "#f6f1e7", "ink": "#1d1a16", "accent": "#b4532a"}
PAPER_DARK = {"bg": "#1a1815", "ink": "#efe7d9", "accent": "#e08a5f"}

# Durdur yolunun çağırabileceği tek host işlevleri: hiçbiri model çağırmaz.
STOP_CALLS = {"chat_cancel", "cancel_request", "desktop_task_status", "desktop_task_stop", "desktop_operator_stop"}


def run_node(script: str) -> dict:
    """Uygulama betiğini DOM'suz Node'da yükleyip test betiğini çalıştırır."""
    harness = (
        "globalThis.window=globalThis;"
        "globalThis.document={addEventListener(){},documentElement:{dataset:{}}};"
        + APPLICATION_JS
        + "\n;(async()=>{" + script + "})().then(r=>console.log(JSON.stringify(r)),"
        "e=>{console.log(JSON.stringify({error:String(e&&e.stack||e)}))});"
    )
    out = subprocess.run([NODE, "-"], input=harness.encode("utf-8"), capture_output=True, timeout=30)
    text = out.stdout.decode("utf-8").strip().splitlines()
    if not text:
        raise AssertionError(out.stderr.decode("utf-8", "replace"))
    return json.loads(text[-1])


class DocumentTests(unittest.TestCase):
    def test_single_script_block(self):
        html = document.build_document()
        self.assertEqual(len(re.findall(r"<script\b", html)), 1)
        self.assertEqual(re.findall(r"<script>(.*?)</script>", SCRIPT_DOCUMENT, re.S), [APPLICATION_JS])
        self.assertEqual(APPLICATION_JS, "".join(SCRIPT_PARTS))

    def test_no_remote_resources(self):
        html = document.build_document()
        self.assertIsNone(re.search(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//""", html))
        self.assertNotIn("@import", html)
        self.assertNotIn("url(http", html)

    def test_document_starts_with_turkish_html_for_theme_hook(self):
        self.assertIn('<html lang="tr">', document.build_document())

    def test_shell_keeps_brand_menu_stop_and_window_controls(self):
        for marker in ('id="searchBtn"', 'id="directory"', 'id="stop"', 'id="settingsBtn"', 'id="convList"',
                       'id="draft"', 'id="send"', 'id="teamPill"', 'id="alerts"',
                       'pywebview-drag-region', 'data-win="minimize"', 'data-win="close"', '>SpeS<'):
            self.assertIn(marker, SHELL_MARKUP)

    def test_prototype_only_controls_are_absent(self):
        html = document.build_document()
        for marker in ('id="scenario"', 'id="phase"', "Örnek yazımı tamamla", "Örnek görevi bitir",
                       "Atlas", "İŞ 024", "TASARIM ÖRNEĞİ"):
            self.assertNotIn(marker, html)

    def test_tokens_match_design_values(self):
        light, dark = TOKENS_CSS.split('html[data-theme="dark"]')
        for name, value in PAPER.items():
            self.assertIn(f"--{name}:{value}", light)
        for name, value in PAPER_DARK.items():
            self.assertIn(f"--{name}:{value}", dark)
        self.assertIn("Sitka", TOKENS_CSS)
        self.assertNotIn("--motion-", TOKENS_CSS)  # fizik yok

    def test_two_surfaces_only(self):
        self.assertIn('id="conv"', SHELL_MARKUP)
        self.assertIn('id="settingsView"', SHELL_MARKUP)
        self.assertEqual(len(re.findall(r"<main\b", SHELL_MARKUP)), 2)
        for gone in ('id="wire"', 'id="leader"', 'id="slots"', "createOrbit"):
            self.assertNotIn(gone, document.build_document())

    def test_gui_ships_the_app_document(self):
        self.assertEqual(gui._HTML, document.build_document())
        self.assertFalse(hasattr(gui, "select_document"))


# pywebview js_api yüzeyi (eski test_gui_frontend_boundary, taban 59e3533): ekleme serbest, silme/yeniden adlandırma yok.
BASELINE_API = frozenset("""
agent_center_cancel agent_center_dispatch agent_center_status cancel_request
cancel_task chat_cancel chat_continue chat_delete chat_delete_project chat_models
chat_new chat_poll chat_prepare_resume chat_response_detail chat_select chat_send
chat_set_agent chat_set_model chat_set_project chat_status cleanup_before_exit
clear_history close configure_api coordination_approve coordination_cancel_plan
coordination_pick_app coordination_pick_log coordination_prepare coordination_route
coordination_status coordination_stop copy_mobile_token desktop_operator_start
desktop_operator_status desktop_operator_stop desktop_operator_windows
desktop_task_status desktop_task_stop diagnostics_apply_repair diagnostics_cancel
diagnostics_discard_repair diagnostics_learned_applications diagnostics_prepare_repair
diagnostics_select_application diagnostics_start diagnostics_status get_stats health
minimize mobile_access natural_approve natural_deny natural_start natural_status
onboarding_begin onboarding_refresh onboarding_status ping project_pick_add
project_select provider_probe push_to_talk quick_action send_chat set_compact
set_full_access set_safe_mode set_screen_advisor set_tool_source set_tts_enabled tasks
toggle_wake_word tool_permissions ui_events voice_status writer_recovery_acknowledge
writer_recovery_inspect
""".split())


class BoundaryTests(unittest.TestCase):
    def test_pywebview_api_surface_is_preserved(self):
        current = {n for n in dir(gui.Api) if not n.startswith("_") and callable(getattr(gui.Api, n))}
        self.assertEqual(sorted(BASELINE_API - current), [])

    def test_ui_package_contains_only_python_modules(self):
        files = [f for f in (ROOT / "ui").rglob("*") if f.is_file() and "__pycache__" not in f.parts]
        self.assertTrue(files)
        self.assertEqual([f.name for f in files if f.suffix != ".py"], [])

    def test_document_keeps_the_content_security_policy(self):
        html = document.build_document()
        self.assertTrue(html.startswith(document.DOCUMENT_HEAD))
        for part in ("object-src 'none'", "base-uri 'none'", "form-action 'none'"):
            self.assertIn(part, document.DOCUMENT_POLICY)

    def test_gui_imports_the_document_statically_for_pyinstaller(self):
        source = (ROOT / "gui.py").read_text(encoding="utf-8")
        self.assertIn("from ui.app.document import build_document", source)


class ScriptRuleTests(unittest.TestCase):
    def test_api_names_are_public_gui_methods(self):
        names = set(re.findall(r"""\b(?:call|write|act|teamWrite)\(\s*['"]([a-z_0-9]+)['"]""", APPLICATION_JS))
        names |= set(re.findall(r"\bapi\.([a-z_0-9]+)", APPLICATION_JS))
        public = {n for n in dir(gui.Api) if not n.startswith("_") and callable(getattr(gui.Api, n))}
        self.assertTrue(names)
        self.assertEqual(sorted(names - public), [])

    def test_dynamic_text_never_uses_innerhtml(self):
        # innerHTML yalnız betikteki sabit SVG ikonları için; dinamik veri textContent ile girer.
        for line in APPLICATION_JS.splitlines():
            if "innerHTML" in line:
                self.assertRegex(line, r"innerHTML\s*=\s*(ICONS\.[a-zA-Z]+|'')")

    def test_mobile_code_and_secrets_never_logged(self):
        self.assertNotIn("console.log", APPLICATION_JS)


@unittest.skipUnless(NODE, "node gerekli")
class AdapterBehaviourTests(unittest.TestCase):
    def test_host_hooks_defined(self):
        r = run_node("return ['onWakeDetected','onWakeTimeout','onVoiceResult'].map(n=>typeof window[n])"
                     ".concat([typeof (window.SpeSNotionTools&&window.SpeSNotionTools.update)]);")
        self.assertEqual(r, ["function"] * 4)

    def test_call_normalizes_host_envelope(self):
        r = run_node("""
          window.pywebview={api:{ping:async()=>({status:'ok',data:{pong:1}}),
                                 tasks:async()=>({status:'error',message:'yok',data:{reason:'x'}})}};
          const a=await SpeS.call('ping',[]); const b=await SpeS.call('tasks',[]);
          return [a.ok,a.data.pong,b.ok,b.error];""")
        self.assertEqual(r, [True, 1, False, "yok"])

    def test_request_id_is_ascii_and_bounded(self):
        r = run_node("const ids=[1,2,3].map(()=>SpeS.requestId('chat_send'));"
                     "return [new Set(ids).size, ids.every(i=>/^[\\x21-\\x7e]{1,80}$/.test(i))];")
        self.assertEqual(r, [3, True])

    def test_lost_reply_rereads_instead_of_resending(self):
        r = run_node("""
          let sends=0, reads=0;
          window.pywebview={api:{chat_send:()=>{sends++;return new Promise(()=>{})}}};
          SpeS.timeoutMs=30;
          const res=await SpeS.call('chat_send',['x'],{write:true,reread:()=>{reads++}});
          await new Promise(r=>setTimeout(r,60));
          return [sends,reads,res.ok,res.error_code];""")
        self.assertEqual(r, [1, 1, False, "unconfirmed"])

    def test_write_retry_reuses_request_id(self):
        r = run_node("""
          const seen=[];
          window.pywebview={api:{chat_send:async(...a)=>{seen.push(a.at(-1));
              return seen.length===1?{status:'error',message:'meşgul'}:{status:'ok',data:{}}}}};
          const id=SpeS.requestId('chat_send');
          await SpeS.call('chat_send',['x',id],{write:true});
          await SpeS.call('chat_send',['x',id],{write:true});
          return seen;""")
        self.assertEqual(len(r), 2)
        self.assertEqual(r[0], r[1])

    def test_stop_calls_host_without_model(self):
        r = run_node("""
          const called=[];
          const rec=n=>async(...a)=>{called.push(n);return {status:'ok',data:{}}};
          window.pywebview={api:new Proxy({}, {get:(_,n)=>rec(n)})};
          await SpeS.stopAll({silent:true});
          return called;""")
        self.assertTrue(r)
        self.assertLessEqual(set(r), STOP_CALLS)
        self.assertIn("chat_cancel", r)

    def test_stop_invalidates_pending_writes(self):
        r = run_node("""
          let release;
          window.pywebview={api:{chat_send:()=>new Promise(r=>{release=r}),
            chat_cancel:async()=>({status:'ok',data:{}}),cancel_request:async()=>({status:'ok'}),
            desktop_operator_stop:async()=>({status:'ok'})}};
          const p=SpeS.call('chat_send',['x'],{write:true});
          await SpeS.stopAll({silent:true});
          release({status:'ok',data:{}});
          const res=await p;
          return [res.ok,res.error_code];""")
        self.assertEqual(r, [False, "stopped"])


if __name__ == "__main__":
    unittest.main()
