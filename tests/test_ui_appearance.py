"""Kâğıt görünümü: varsayılan Windows'a uyar; eski "theme" tercihi yeni arayüzü etkilemez."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import ui_preferences
from tests.test_ui_shell import NODE, run_node
from ui.app.tokens import TOKENS_CSS


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "ui-preferences.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_follows_windows(self):
        self.assertEqual(ui_preferences.load_ui_preferences(self.path)["appearance"], "system")
        html = ui_preferences.apply_to_document('<html lang="tr">', self.path)
        self.assertEqual(html, '<html lang="tr" data-theme="system">')

    def test_old_dark_theme_choice_is_not_read(self):
        self.path.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
        self.assertEqual(ui_preferences.load_ui_preferences(self.path)["appearance"], "system")

    def test_explicit_choice_wins(self):
        ui_preferences.save_ui_preference("appearance", "dark", self.path)
        self.assertIn('data-theme="dark"', ui_preferences.apply_to_document('<html lang="tr">', self.path))

    def test_window_background_follows_windows_before_first_paint(self):
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=True):
            self.assertEqual(ui_preferences.window_background(self.path), "#1a1815")
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=False):
            self.assertEqual(ui_preferences.window_background(self.path), "#f6f1e7")
        ui_preferences.save_ui_preference("appearance", "light", self.path)
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=True):
            self.assertEqual(ui_preferences.window_background(self.path), "#f6f1e7")

    def test_windows_reading_never_raises(self):
        self.assertIn(ui_preferences.windows_prefers_dark(), (True, False))

    def test_css_follows_the_system_without_script(self):
        # Sistem modunda koyu değerler yalnız Windows koyuyken, betik beklemeden uygulanır.
        self.assertIn('@media (prefers-color-scheme:dark){html[data-theme="system"]{', TOKENS_CSS)
        dark_block = TOKENS_CSS.split('html[data-theme="dark"]{')[1].split("}")[0]
        system_block = TOKENS_CSS.split('html[data-theme="system"]{')[1].split("}")[0]
        self.assertEqual(dark_block, system_block)

    @unittest.skipUnless(NODE, "node gerekli")
    def test_script_keeps_system_mode(self):
        r = run_node("SpeS.applyTheme('system'); const a=document.documentElement.dataset.theme;"
                     "SpeS.applyTheme('dark'); const b=document.documentElement.dataset.theme;"
                     "SpeS.applyTheme('bozuk'); return [a,b,document.documentElement.dataset.theme];")
        self.assertEqual(r, ["system", "dark", "system"])


if __name__ == "__main__":
    unittest.main()
