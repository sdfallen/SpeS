"""İş sürerken proje görünür ve gezinme serbesttir (19 Ara)."""
import os
import time
import unittest

from core.local_preview import changed_since
from tests import test_work_panel
from tests.test_ui_shell import NODE, run_node
from ui.app.js_chat import JAVASCRIPT as CHAT_JS

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40


class PanelLiveTests(unittest.TestCase):
    setUp = test_work_panel.WorkPanelTests.setUp
    tearDown = test_work_panel.WorkPanelTests.tearDown

    def write(self, rel, age=0):
        path = self.project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PNG)
        at = time.time() + 5 - age
        os.utime(path, (at, at))

    def ask(self):
        for path in self.project.rglob("*"):
            os.utime(path, (1, 1))
        self.chat.store.append_message(self.cid, "user", "oyun yap", sender="user", metadata={})

    def test_nothing_before_a_request_or_change(self):
        self.assertEqual(self.chat.panel_live(self.cid)["count"], 0)
        self.ask()
        self.assertEqual(self.chat.panel_live(self.cid)["count"], 0)

    def test_agent_screenshot_wins_over_game_textures(self):
        self.ask()
        self.write("doku/tas.png")
        self.write("spes-goruntu/01.png", age=2)
        self.write("spes-goruntu/02.png", age=1)
        live = self.chat.panel_live(self.cid)
        self.assertEqual(live["count"], 3)
        self.assertEqual([i["path"] for i in live["images"]], ["spes-goruntu/02.png", "spes-goruntu/01.png"])
        self.assertEqual(self.chat.panel_read(self.cid, "live", "spes-goruntu/02.png")["kind"], "image")

    def test_only_new_pictures_are_readable(self):
        self.ask()
        self.write("spes-goruntu/01.png")
        for bad in ("gizli.txt", "index.html", "../x.png", "spes-goruntu/yok.png"):
            with self.subTest(bad=bad), self.assertRaises(PermissionError):
                self.chat.panel_read(self.cid, "live", bad)

    def test_dependencies_hidden_and_secret_files_are_skipped(self):
        for rel in ("node_modules/three/a.png", ".git/b.png", ".env"):
            self.write(rel)
        self.assertEqual(changed_since(self.project, time.time() + 1), [])

    def test_the_walk_is_bounded(self):
        for i in range(8):
            self.write(f"d{i}/a.png")
        self.assertLessEqual(len(changed_since(self.project, 0, limit=3)), 3)


class NavigationRuleTests(unittest.TestCase):
    def test_a_running_team_never_locks_navigation(self):
        for name in ("openConversation", "openSpace", "newConversation"):
            start = CHAT_JS.index("function %s(" % name)
            self.assertNotIn("st.active", CHAT_JS[start:CHAT_JS.index("\n  }\n", start)])

    @unittest.skipUnless(NODE, "node gerekli")
    def test_stop_words_stop_but_sentences_do_not(self):
        out = run_node("return ['Dur','dur!','Durdur','STOP','Durum ne?','Dur menüsünü düzelt',''].map(SpeS.isStopText);")
        self.assertEqual(out, [True, True, True, True, False, False, False])


if __name__ == "__main__":
    unittest.main()
