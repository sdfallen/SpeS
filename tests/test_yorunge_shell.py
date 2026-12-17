"""Yörünge arayüzü, dilim 1: çerçeve, köprü adaptörü ve güvenlik kuralları."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import gui
from ui.yorunge import document
from ui.yorunge.app_js import APPLICATION_JS, SCRIPT_DOCUMENT, SCRIPT_PARTS
from ui.yorunge.shell import SHELL_MARKUP
from ui.yorunge.tokens import TOKENS_CSS

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")

# motion.md / visual-values.json @ ab5ce2c: kullanıcı B2'de bu değerleri onayladı.
APPROVED_MOTION = {
    "stepHz": "120", "mass": "1", "homeK": "162", "homeD": "14", "tetherK": "68", "tetherD": "4",
    "pointerK": "1800", "pointerD": "72", "air": "3.4", "throwMax": "3300", "dragSlop": "5",
    "warning": "0.68", "thresholdMin": "72", "thresholdMax": "110", "thresholdRatio": "0.078",
    "contactK": "3200", "contactD": "45", "restitution": "0.52", "wall": "0.46", "segments": "16",
    "iterations": "7", "gravity": "720", "retention": "0.963", "tipK": "460", "tipD": "31",
    "cutK": "285", "cutD": "22", "panelK": "385", "panelD": "30",
}

# Durdur yolunun çağırabileceği tek host işlevleri: hiçbiri model çağırmaz.
STOP_CALLS = {"chat_cancel", "cancel_request", "desktop_task_stop", "desktop_operator_stop"}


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
        for marker in ('id="switch"', 'id="directory"', 'id="stop"', 'id="theme"',
                       'pywebview-drag-region', 'data-win="minimize"', 'data-win="close"', '>SpeS<'):
            self.assertIn(marker, SHELL_MARKUP)

    def test_prototype_only_controls_are_absent(self):
        html = document.build_document()
        for marker in ('id="scenario"', 'id="phase"', "Örnek yazımı tamamla", "Örnek görevi bitir",
                       "Atlas", "İŞ 024", "TASARIM ÖRNEĞİ"):
            self.assertNotIn(marker, html)

    def test_tokens_match_design_values(self):
        for key, value in APPROVED_MOTION.items():
            self.assertRegex(TOKENS_CSS, rf"--motion-{key}:\s*{re.escape(value)};")
        self.assertIn('html[data-theme="light"]', TOKENS_CSS)

    def test_env_switch_selects_document(self):
        with patch.dict("os.environ", {"SPES_UI": "yorunge"}):
            self.assertEqual(gui.select_document(), document.build_document())
        with patch.dict("os.environ", {"SPES_UI": ""}):
            self.assertEqual(gui.select_document(), gui._HTML)


class ScriptRuleTests(unittest.TestCase):
    def test_api_names_are_public_gui_methods(self):
        names = set(re.findall(r"""\bcall\(\s*['"]([a-z_0-9]+)['"]""", APPLICATION_JS))
        names |= set(re.findall(r"\bapi\.([a-z_0-9]+)", APPLICATION_JS))
        public = {n for n in dir(gui.Api) if not n.startswith("_") and callable(getattr(gui.Api, n))}
        self.assertTrue(names)
        self.assertEqual(sorted(names - public), [])

    def test_dynamic_text_never_uses_innerhtml(self):
        # innerHTML yalnız betikteki sabit SVG ikonları için; dinamik veri textContent ile girer.
        for line in APPLICATION_JS.splitlines():
            if "innerHTML" in line:
                self.assertRegex(line, r"innerHTML\s*=\s*(ICONS\.[a-zA-Z]+|'')")

    def test_chat_never_routes_work(self):
        self.assertNotIn("coordination_route", APPLICATION_JS)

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
