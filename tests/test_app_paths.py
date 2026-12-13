"""Eski "Quartz" verilerinin SpeS adına güvenli taşınması (yalnız eski / ikisi birden / geri alma / temiz kurulum)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import app_paths


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.local, self.home, self.base = root / "local", root / "home", root / "app"
        for d in (self.local, self.home, self.base):
            d.mkdir()
        self.env = patch.dict(os.environ, {"LOCALAPPDATA": str(self.local)})
        self.env.start()
        self.home_patch = patch.object(Path, "home", return_value=self.home)
        self.home_patch.start()

    def tearDown(self):
        self.home_patch.stop()
        self.env.stop()
        self.tmp.cleanup()

    def legacy_layout(self):
        (self.local / "Quartz" / "free_chat").mkdir(parents=True)
        (self.local / "Quartz" / "free_chat" / "keys.json").write_text("{}", encoding="utf-8")
        (self.home / ".quartz").mkdir()
        (self.home / ".quartz" / "agent_limits.json").write_text("{}", encoding="utf-8")
        (self.base / "quartz_conversations.json").write_text('{"c": 1}', encoding="utf-8")
        (self.base / "quartz_entry.log").write_text("log", encoding="utf-8")
        (self.base / "quartz_deleted_chats").mkdir()
        (self.base / ".quartz").mkdir()
        (self.base / "quartz_plugin.py").write_text("# kaynak dosya", encoding="utf-8")
        (self.base / "quartz_notes").mkdir()

    def test_old_only_moves_everything_and_keeps_content(self):
        self.legacy_layout()
        done = app_paths.migrate_legacy(self.base)
        self.assertEqual(len(done), 6)
        self.assertEqual((self.local / "SpeS" / "free_chat" / "keys.json").read_text(encoding="utf-8"), "{}")
        self.assertTrue((self.home / ".spes" / "agent_limits.json").is_file())
        self.assertEqual((self.base / "spes_conversations.json").read_text(encoding="utf-8"), '{"c": 1}')
        self.assertTrue((self.base / "spes_entry.log").is_file())
        self.assertTrue((self.base / "spes_deleted_chats").is_dir())
        self.assertTrue((self.base / ".spes").is_dir())
        self.assertFalse((self.local / "Quartz").exists())
        # kaynak kodu ve tanınmayan klasörler taşınmaz
        self.assertTrue((self.base / "quartz_plugin.py").is_file())
        self.assertTrue((self.base / "quartz_notes").is_dir())
        self.assertEqual(app_paths.migrate_legacy(self.base), [])

    def test_existing_new_name_wins_and_old_is_left_untouched(self):
        self.legacy_layout()
        (self.base / "spes_conversations.json").write_text('{"new": 1}', encoding="utf-8")
        app_paths.migrate_legacy(self.base)
        self.assertEqual((self.base / "spes_conversations.json").read_text(encoding="utf-8"), '{"new": 1}')
        self.assertEqual((self.base / "quartz_conversations.json").read_text(encoding="utf-8"), '{"c": 1}')

    def test_failed_step_rolls_back_and_deletes_nothing(self):
        self.legacy_layout()
        calls = []

        def flaky(old, new):
            if Path(old).name == "quartz_entry.log":
                raise PermissionError(32, "kullanımda")
            calls.append((old, new))
            os.rename(old, new)

        with self.assertRaises(app_paths.MigrationError) as ctx:
            app_paths.migrate_legacy(self.base, rename=flaky)
        self.assertIn("eski yerinde", str(ctx.exception))
        self.assertTrue(calls)  # bazı adımlar yapılmıştı
        self.assertTrue((self.local / "Quartz" / "free_chat" / "keys.json").is_file())
        self.assertTrue((self.home / ".quartz").is_dir())
        self.assertTrue((self.base / "quartz_conversations.json").is_file())
        self.assertFalse((self.local / "SpeS").exists())
        self.assertFalse((self.base / "spes_conversations.json").exists())

    def test_an_existing_spes_folder_is_merged_into_not_skipped(self):
        # Before the rename SpeS already kept diagnostics and repair backups in %LOCALAPPDATA%\\SpeS,
        # so that folder exists on real computers: the old folder's contents must still move.
        self.legacy_layout()
        (self.local / "Quartz" / "tools" / "workbench").mkdir(parents=True)
        (self.local / "Quartz" / "tools" / "workbench" / "w.txt").write_text("w", encoding="utf-8")
        (self.local / "Quartz" / "ui-preferences.json").write_text('{"theme": "old"}', encoding="utf-8")
        (self.local / "SpeS" / "diagnostics").mkdir(parents=True)
        (self.local / "SpeS" / "tools" / "rea").mkdir(parents=True)
        (self.local / "SpeS" / "ui-preferences.json").write_text('{"theme": "new"}', encoding="utf-8")
        app_paths.migrate_legacy(self.base)
        self.assertEqual((self.local / "SpeS" / "free_chat" / "keys.json").read_text(encoding="utf-8"), "{}")
        self.assertTrue((self.local / "SpeS" / "tools" / "workbench" / "w.txt").is_file())
        self.assertTrue((self.local / "SpeS" / "tools" / "rea").is_dir())
        self.assertTrue((self.local / "SpeS" / "diagnostics").is_dir())
        # the new file wins; the old one stays where it was, so the emptied old folder is kept for it
        self.assertEqual((self.local / "SpeS" / "ui-preferences.json").read_text(encoding="utf-8"), '{"theme": "new"}')
        self.assertEqual((self.local / "Quartz" / "ui-preferences.json").read_text(encoding="utf-8"), '{"theme": "old"}')
        self.assertEqual(app_paths.leftovers(self.base), [self.local / "Quartz" / "ui-preferences.json"])
        self.assertEqual(sorted(p.name for p in (self.local / "Quartz").iterdir()), ["ui-preferences.json"])
        self.assertEqual(app_paths.migrate_legacy(self.base), [])

    def test_an_emptied_old_folder_is_removed_after_a_merge(self):
        (self.local / "Quartz" / "jobs" / "j1").mkdir(parents=True)
        (self.local / "SpeS" / "diagnostics").mkdir(parents=True)
        app_paths.migrate_legacy(self.base)
        self.assertTrue((self.local / "SpeS" / "jobs" / "j1").is_dir())
        self.assertFalse((self.local / "Quartz").exists())

    def test_a_failed_merge_step_rolls_back(self):
        self.legacy_layout()
        (self.local / "SpeS" / "diagnostics").mkdir(parents=True)

        def flaky(old, new):
            if Path(old).name == "quartz_entry.log":
                raise PermissionError(32, "kullanımda")
            os.rename(old, new)

        with self.assertRaises(app_paths.MigrationError):
            app_paths.migrate_legacy(self.base, rename=flaky)
        self.assertTrue((self.local / "Quartz" / "free_chat" / "keys.json").is_file())
        self.assertFalse((self.local / "SpeS" / "free_chat").exists())
        self.assertEqual(sorted(p.name for p in (self.local / "SpeS").iterdir()), ["diagnostics"])

    def test_old_settings_names_still_apply_unless_the_new_one_is_set(self):
        env = {"QUARTZ_CODEX_PATH": "C:/old/codex.exe", "QUARTZ_LOW_SPEC": "1", "SPES_LOW_SPEC": "0", "PATH": "x"}
        self.assertEqual(app_paths.adopt_legacy_env(env), ["SPES_CODEX_PATH"])
        self.assertEqual(env["SPES_CODEX_PATH"], "C:/old/codex.exe")
        self.assertEqual(env["SPES_LOW_SPEC"], "0")

    def test_nothing_to_do_on_fresh_install(self):
        self.assertEqual(app_paths.migrate_legacy(self.base), [])

    def test_legacy_sender_is_normalized(self):
        self.assertEqual(app_paths.normalize_sender("quartz"), "spes")
        self.assertEqual(app_paths.normalize_sender("codex"), "codex")

    def test_saved_chats_read_old_sender_ids_as_spes(self):
        from core.conversation_store import ConversationStore
        path = self.base / "spes_conversations.json"
        path.write_text(json.dumps({"active_id": "c1", "conversations": {"c1": {
            "id": "c1", "title": "Eski", "agent": "quartz", "messages": [
                {"id": "m1", "role": "assistant", "sender": "quartz", "recipient": "user", "content": "Merhaba",
                 "metadata": {"sender": "quartz", "recipient": "user"}},
                {"id": "m2", "role": "user", "sender": "user", "recipient": "quartz", "content": "Selam",
                 "metadata": {"recipient": "quartz"}}]}}}), encoding="utf-8")
        conv = ConversationStore(path).get("c1")
        self.assertEqual(conv["agent"], "spes")
        self.assertEqual([(m["sender"], m["recipient"]) for m in conv["messages"]],
                         [("spes", "user"), ("user", "spes")])
        self.assertEqual([m["metadata"].get("sender") for m in conv["messages"]], ["spes", None])
        self.assertEqual(conv["messages"][1]["metadata"]["recipient"], "spes")
        self.assertEqual([m["content"] for m in conv["messages"]], ["Merhaba", "Selam"])


if __name__ == "__main__":
    unittest.main()
