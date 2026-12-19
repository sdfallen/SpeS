"""Ajan çalışırken ne yaptığı sohbette görünür (19 Ara: yeni arayüzde kaybolmuştu)."""
import json
import unittest

from tests.test_ui_shell import NODE, run_node
from ui.app.app_js import APPLICATION_JS

STEPS = [{"now": "a.py dosyasını okuyor", "done": "a.py dosyasını okudu", "at": 100},
         {"now": "Testleri çalıştırıyor", "done": "Testleri çalıştırdı", "at": 110}]


@unittest.skipUnless(NODE, "node gerekli")
class LiveActivityTests(unittest.TestCase):
    def view(self, entry):
        return run_node("return SpeS.liveView(%s,60,165);" % json.dumps(entry))

    def test_running_step_is_not_listed_as_done(self):
        v = self.view({"activity_steps": STEPS, "activity_step_live": True, "activity_now": "Testleri çalıştırıyor"})
        self.assertEqual([s["text"] for s in v["done"]], ["a.py dosyasını okudu"])
        self.assertEqual((v["now"], v["time"]), ("Testleri çalıştırıyor", "1:45"))

    def test_thinking_after_a_finished_step(self):
        v = self.view({"activity_steps": STEPS, "activity_step_live": False, "activity_now": "Düşünüyor…"})
        self.assertEqual((len(v["done"]), v["now"]), (2, "Düşünüyor…"))

    def test_no_data_still_says_something(self):
        self.assertEqual(self.view(None)["now"], "Başlıyor…")

    def test_note_names_only_running_agents(self):
        note = run_node("return SpeS.liveNote(%s);" % json.dumps({
            "claude": {"status": "completed", "activity_now": "x"},
            "codex": {"status": "running", "activity_now": "Kodda arıyor"}}))
        self.assertEqual(note, "Fides: Kodda arıyor")

    def test_poll_feeds_the_view(self):
        self.assertIn("d.agent_progress", APPLICATION_JS)


if __name__ == "__main__":
    unittest.main()
