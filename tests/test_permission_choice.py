"""İş kutusundaki yetki seçimi (Salt okuma / Proje / Tam Yetki) konuşmada saklanır.

Eski kayıtlar ``permission_level`` alanını her açılışta "full"e zorluyordu; bu bir seçim değildi.
Seçim yalnız seçiciyi doldurur: her iş gönderimde yine ayrı onay ister ve yetkiyi turun kendi
seviyesi belirler.
"""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import gui
import main
from core.agent_chat import AgentChatService
from core.conversation_store import DEFAULT_PERMISSION, ConversationStore
from ui.app.js_chat import JAVASCRIPT as CHAT_JS


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "chats.json"
        self.store = ConversationStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def levels(self, store, cid):
        listed = [c["permission_level"] for c in store.list() if c["id"] == cid]
        return [store.get(cid)["permission_level"], store.select(cid)["permission_level"],
                store.get_active()["permission_level"], *listed]

    def test_new_conversation_starts_at_project(self):
        cid = self.store.create("Yeni", space="work")["id"]
        self.assertEqual(DEFAULT_PERMISSION, "project")
        self.assertEqual(self.levels(self.store, cid), ["project"] * 4)

    def test_each_choice_survives_reopen_and_restart(self):
        for level in ("read-only", "project", "full"):
            with self.subTest(level=level):
                cid = self.store.create("İş", space="work")["id"]
                self.assertEqual(self.store.set_permission_level(cid, level), level)
                self.assertEqual(self.levels(self.store, cid), [level] * 4)
                self.assertEqual(self.levels(ConversationStore(self.path), cid), [level] * 4)

    def test_choice_is_per_conversation(self):
        a = self.store.create("A", space="work")["id"]
        b = self.store.create("B", space="work")["id"]
        self.store.set_permission_level(a, "read-only")
        self.assertEqual(self.store.get(a)["permission_level"], "read-only")
        self.assertEqual(self.store.get(b)["permission_level"], "project")

    def test_old_forced_full_is_not_read_as_a_choice(self):
        cid = self.store.create("Eski", space="work")["id"]
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data["conversations"][cid]["permission_level"] = "full"
        data.setdefault("preferences", {})["permission_level"] = "full"
        self.path.write_text(json.dumps(data), encoding="utf-8")
        loaded = ConversationStore(self.path)
        self.assertEqual(self.levels(loaded, cid), ["project"] * 4)
        self.assertEqual(loaded.preferences()["permission_level"], "project")

    def test_bad_level_and_unknown_conversation_are_refused(self):
        cid = self.store.get_active()["id"]
        before = self.path.read_bytes()
        for bad in ("", "admin", "FULL", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.set_permission_level(cid, bad)
        with self.assertRaises(KeyError):
            self.store.set_permission_level("yok", "full")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.store.get(cid)["permission_level"], "project")


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.service = AgentChatService(MagicMock(), Path(self.temp.name) / "chats.json")
        self.cid = self.service.store.get_active()["id"]

    def tearDown(self):
        self.temp.cleanup()

    def test_ipc_saves_choice_and_refuses_bad_input(self):
        server = main.IPCServer(MagicMock())
        server._agent_chat = self.service
        ok = server._dispatch_action({"action": "chat_set_permission",
                                      "data": {"conversation_id": self.cid, "permission_level": "read-only"}})
        self.assertEqual(ok["status"], "ok")
        self.assertEqual(ok["data"]["permission_level"], "read-only")
        self.assertEqual(self.service.store.get(self.cid)["permission_level"], "read-only")
        for data in ({"conversation_id": self.cid, "permission_level": "root"},
                     {"conversation_id": "yok", "permission_level": "full"}):
            with self.subTest(data=data):
                self.assertEqual(server._dispatch_action({"action": "chat_set_permission", "data": data})["status"],
                                 "error")
        self.assertEqual(self.service.store.get(self.cid)["permission_level"], "read-only")

    def test_gui_forwards_choice_only(self):
        with patch.object(gui, "ipc_send", return_value={"status": "ok"}) as send:
            gui.Api().chat_set_permission("c1", "full")
        send.assert_called_once_with("chat_set_permission", {"conversation_id": "c1", "permission_level": "full"})


class ComposerTests(unittest.TestCase):
    def test_picker_reads_and_saves_the_conversation_choice(self):
        self.assertNotIn("dataset.touched", CHAT_JS)
        self.assertIn("perm.value = permissionOf(c);", CHAT_JS)
        self.assertIn("$('#perm').addEventListener('change', function () { savePermission(conv(), $('#perm').value); });",
                      CHAT_JS)
        self.assertEqual(len(re.findall(r"call\('chat_set_permission'", CHAT_JS)), 1)

    def test_resume_draft_saves_read_only(self):
        draft = CHAT_JS[CHAT_JS.index("function openWorkDraft"):]
        draft = draft[:draft.index("function addFiles")]
        self.assertIn("savePermission(conv(), 'read-only')", draft)

    def test_sending_still_asks_before_writing(self):
        self.assertIn("if (plan.confirm) { SpeS.confirm(", CHAT_JS)


if __name__ == "__main__":
    unittest.main()
