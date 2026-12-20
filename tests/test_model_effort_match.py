"""Model adı düzeyi belirliyorsa kayıtlı düzey ona uyar (18 Ara: Eos her işte düşüyordu)."""
import tempfile
import unittest
from pathlib import Path

from core.antigravity_runtime import AntigravityRuntime
from core.conversation_store import ENCODED_EFFORTS, ConversationStore
from core.response_style import DETAIL_MARKER
from tests.test_ui_shell import NODE, run_node


class ModelEffortMatchTests(unittest.TestCase):
    def test_saved_mismatch_is_repaired_when_read(self):
        out = ConversationStore._normalize_models({"antigravity": {"model": "gemini-4-neon-high", "effort": "medium"}})
        self.assertEqual(out["antigravity"], {"model": "gemini-4-neon-high", "effort": "high"})

    def test_new_choice_is_saved_consistently(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ConversationStore(Path(folder) / "chat.json")
            cid = store.get_active()["id"]
            saved = store.update_agent_model(cid, "antigravity", model="gemini-4-neon-high", effort="medium")
            self.assertEqual(saved["effort"], "high")
            self.assertEqual(store.get_agent_model(cid, "antigravity")["effort"], "high")

    def test_free_effort_and_other_agents_are_untouched(self):
        out = ConversationStore._normalize_models({"antigravity": {"model": "gemini-x", "effort": "low"},
                                                   "codex": {"model": "gpt-x-max", "effort": "low"}})
        self.assertEqual((out["antigravity"]["effort"], out["codex"]["effort"]), ("low", "low"))

    def test_effort_list_matches_the_runtime(self):
        self.assertEqual(list(ENCODED_EFFORTS), AntigravityRuntime.SUPPORTED_EFFORTS)


@unittest.skipUnless(NODE, "node gerekli")
class FailedReplyTests(unittest.TestCase):
    def test_detail_is_split_and_request_is_found(self):
        out = run_node("var m=[{id:'1',role:'user',content:'oyun yap'},{id:'2',role:'assistant',status:'failed',"
                       "content:'Başarısız.\\n\\n%s\\nneden'}];var v=SpeS.messageView(m[1]);"
                       "return [v.kind,v.text,v.detail,SpeS.requestBefore(m,'2'),SpeS.requestBefore(m,'yok')];" % DETAIL_MARKER)
        self.assertEqual(out, ["err", "Başarısız.", "neden", "oyun yap", ""])


@unittest.skipUnless(NODE, "node gerekli")
class JobInternalMessageTests(unittest.TestCase):
    def test_spes_job_instruction_is_not_shown_as_the_users(self):
        # Taş görevi ve kabul denetimi core.agent_chat'te role "user" ile kaydedilir (job_internal).
        out = run_node("var a=SpeS.messageView({id:'1',role:'user',sender:'user',metadata:{job_internal:'milestone'},"
                       "content:'UZUN İŞ — KİLOMETRE TAŞI GÖREVİ.\\nHEDEF: oyun yap\\nŞU ANKİ TAŞ: m2 — Menü'});"
                       "var b=SpeS.messageView({id:'2',role:'user',sender:'user',metadata:{job_internal:'review'},"
                       "content:'UZUN İŞ — KABUL DENETİMİ.\\nTAŞ: Menü'});"
                       "var c=SpeS.messageView({id:'3',role:'user',sender:'user',content:'oyun yap'});"
                       "return [a.kind,a.name,a.summary,b.kind,b.summary,c.kind,c.name];")
        self.assertEqual(out, ["internal", "SpeS", "Kilometre taşı görevi verildi: m2 — Menü",
                               "internal", "Kabul denetimi istendi: Menü", "user", "Sen"])


if __name__ == "__main__":
    unittest.main()
