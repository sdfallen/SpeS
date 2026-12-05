"""Eski "Quartz" verilerinin SpeS adına güvenli taşınması."""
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

    def test_nothing_to_do_on_fresh_install(self):
        self.assertEqual(app_paths.migrate_legacy(self.base), [])

    def test_legacy_sender_is_normalized(self):
        self.assertEqual(app_paths.normalize_sender("quartz"), "spes")
        self.assertEqual(app_paths.normalize_sender("codex"), "codex")


if __name__ == "__main__":
    unittest.main()
