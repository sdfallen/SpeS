"""PR #83 ve #85 bağımsız incelemesi (19 Ara): her bulgu önce düşen bir testle gösterildi."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.local_preview import SHOT_DIR, changed_since
from tests.test_team_turn import TeamRun, make_chat
from tests.test_ui_shell import NODE, run_node


class FailedLaunchTests(unittest.TestCase):
    """18 Ara (Eos): ajan hiç başlatılamayınca balonu 'starting' kalıyor, ekranda süre sayıyordu."""

    def test_a_teammate_that_cannot_start_does_not_stay_starting(self):
        with tempfile.TemporaryDirectory() as directory:
            chat = make_chat(directory)
            run = TeamRun(chat)

            def refuse(*args, **kwargs):
                raise ValueError("Selected model already fixes its effort; select the matching model variant")

            run.agy = refuse
            # Plan, eleştiri, yapım ve denetim adımları: konuşma turundaki gibi her balon kendi hatasını söyler.
            turn = run.run("Bir giriş sayfası yap ve testlerini çalıştır", write=True, confirm_write=True,
                           full_access=True)
            chat._diagnostics.close()
            messages = chat.store.get(turn["conversation_id"])["messages"]
        eos = [m for m in messages if m.get("role") == "assistant"
               and (m.get("metadata") or {}).get("sender") == "antigravity"]
        self.assertGreaterEqual(len(eos), 2)
        self.assertNotIn(turn["status"], {"running"})
        for message in eos:
            self.assertNotIn(message["metadata"]["status"], {"starting", "running"})
            self.assertEqual(message["metadata"]["status"], "failed")
            self.assertTrue(message["content"].strip(), "the failed bubble says why")


class UnfinishedStepTests(unittest.TestCase):
    """Bitmemiş adım, hata ya da yeniden denemede bitmiş (✓) görünmez."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.chat = make_chat(self.tmp.name)
        self.cid = self.chat.store.get_active()["id"]
        self.mid = self.chat.store.append_message(self.cid, "assistant", "", sender="codex",
                                                  metadata={"status": "running"})["id"]
        self.chat._active_turn = {"turn_id": "t1", "conversation_id": self.cid, "message_id": self.mid,
                                  "message_ids": [self.mid], "status": "running", "agent": "codex"}
        self.chat._set_turn_progress("Fides yanıtlıyor...", current_msg_id=self.mid, agent="codex")
        entry = self.chat._active_turn["agent_progress"]["codex"]
        entry.update(activity_steps=[{"now": "a.py okuyor", "done": "a.py dosyasını okudu", "at": 1},
                                     {"now": "Testleri çalıştırıyor", "done": "Testleri çalıştırdı", "at": 2}],
                     activity_step_live=True, activity_now="Testleri çalıştırıyor")

    def tearDown(self):
        self.chat._diagnostics.close()
        self.tmp.cleanup()

    def test_a_failed_reply_does_not_list_its_running_step_as_done(self):
        self.chat._publish_run_update(self.cid, self.mid, "Hata", {"status": "failed", "agent": "codex"})
        msg = next(m for m in self.chat.store.get(self.cid)["messages"] if m["id"] == self.mid)
        self.assertEqual([s["text"] for s in msg["metadata"]["steps"]], ["a.py dosyasını okudu"])

    def test_a_completed_reply_keeps_every_step(self):
        self.chat._active_turn["agent_progress"]["codex"]["activity_step_live"] = False
        self.chat._publish_run_update(self.cid, self.mid, "Bitti", {"status": "completed", "agent": "codex"})
        msg = next(m for m in self.chat.store.get(self.cid)["messages"] if m["id"] == self.mid)
        self.assertEqual(len(msg["metadata"]["steps"]), 2)

    def test_a_retry_does_not_turn_the_interrupted_step_into_a_finished_one(self):
        self.chat._set_turn_progress("Yeniden deniyor...", current_msg_id=self.mid, agent="codex")
        entry = self.chat._active_turn["agent_progress"]["codex"]
        done = entry.get("activity_steps") if not entry.get("activity_step_live") else entry["activity_steps"][:-1]
        self.assertEqual([s["done"] for s in done], ["a.py dosyasını okudu"])


class BigProjectShotTests(unittest.TestCase):
    """Çok dosyalı projede ajanın ekran görüntüsü sınırlı taramanın dışında kalmamalı."""

    def test_agent_screenshot_is_found_even_past_the_scan_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            since = time.time() - 60
            for i in range(30):
                (root / "Assets" / f"d{i}").mkdir(parents=True)
                (root / "Assets" / f"d{i}" / "tex.png").write_bytes(b"x")
            shot = root / SHOT_DIR / "01.png"
            shot.parent.mkdir()
            shot.write_bytes(b"x")
            for path in root.rglob("*.png"):
                if path != shot:
                    os.utime(path, (1, 1))
            found = [rel for rel, _ in changed_since(root, since, limit=10)]
        self.assertIn(SHOT_DIR + "/01.png", found)


@unittest.skipUnless(NODE, "node gerekli")
class StopWordTests(unittest.TestCase):
    def test_turkish_capital_i_is_a_stop_word(self):
        out = run_node("return ['İptal','İPTAL','iptal','DURDUR'].map(SpeS.isStopText);")
        self.assertEqual(out, [True, True, True, True])

    def test_what_a_stop_word_does(self):
        # Dur, Durdur düğmesiyle aynıdır: çalışan tur, gönderimde olan istek ya da hiçbir şey yokken de durdurur;
        # yalnız sohbeti dinleyen duraklatılmış uzun işe metin olarak gider (job_intent orada durdurur).
        out = run_node("""return [
          SpeS.stopIntent('Dur', {active:true}), SpeS.stopIntent('Dur', {busy:true}),
          SpeS.stopIntent('Dur', {}), SpeS.stopIntent('Dur', {jobOwnsChat:true}),
          SpeS.stopIntent('Dur menüsünü düzelt', {active:true})];""")
        self.assertEqual(out, ["stop", "stop", "stop", "send", "send"])


@unittest.skipUnless(NODE, "node gerekli")
class WrongConversationTests(unittest.TestCase):
    """Sohbet değiştirilirken gelen eski yoklama yanıtı yeni sohbetin yerine çizilmemeli."""

    def test_polled_messages_are_shown_only_in_their_own_conversation(self):
        out = run_node("""
          const a=[{id:'a1'}], b=[{id:'b1'}];
          return [SpeS.messagesFor(a,'A',{id:'B',messages:b}), SpeS.messagesFor(a,'A',{id:'A',messages:b}),
                  SpeS.messagesFor(null,'',{id:'B',messages:b})];""")
        self.assertEqual(out, [[{"id": "b1"}], [{"id": "a1"}], [{"id": "b1"}]])


class ChatSourceRuleTests(unittest.TestCase):
    """İç işlevler DOM'suz Node'da çalışmaz; kuralları kaynaktan denetlenir."""

    def setUp(self):
        from ui.app.js_chat import JAVASCRIPT
        self.js = JAVASCRIPT

    def body(self, name):
        start = self.js.index("function %s(" % name)
        return self.js[start:self.js.index("\n  }\n", start)]

    def test_resume_button_only_when_nothing_runs_anywhere(self):
        # Başka konuşmada iş sürerken resume() hiçbir şey yapmaz; düğme görünüp boşa basılmasın.
        line = next(l for l in self.js.splitlines() if "acts.appendChild(SpeS.button('Devam et'" in l)
        self.assertIn("!st.active", line)
        self.assertNotIn("!here()", line)

    def test_polled_messages_carry_their_conversation(self):
        self.assertIn("st.messagesCid = d.conversation_id", self.body("pollOnce"))
        self.assertIn("SpeS.messagesFor(st.messages, st.messagesCid, conv())", self.body("renderMessages"))

    def test_returning_to_a_conversation_restarts_polling(self):
        # Ücretsiz tur seçili konuşmaya göre yoklanır; geri dönüşte yoklama yeniden başlamalı.
        for name in ("openConversation", "openSpace"):
            self.assertIn(".then(pollOnce)", self.body(name))

    def test_stop_word_is_checked_before_the_busy_guard(self):
        body = self.body("send")
        self.assertLess(body.index("SpeS.stopIntent("), body.index("st.busy || !c.id"))

    def test_project_scan_never_overlaps(self):
        body = self.body("readShot")
        self.assertIn("SpeS.shotDue(st.shotBusy", body)
        self.assertIn(".then(free, free)", body)


@unittest.skipUnless(NODE, "node gerekli")
class ShotDueTests(unittest.TestCase):
    def test_scan_rules(self):
        out = run_node("""return [SpeS.shotDue(true,'a','b',true), SpeS.shotDue(false,'a','a',true),
                                  SpeS.shotDue(false,'a','a',false), SpeS.shotDue(false,'a','b',false)];""")
        self.assertEqual(out, [False, True, False, True])


if __name__ == "__main__":
    unittest.main()
