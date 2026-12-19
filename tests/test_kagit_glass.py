"""Kâğıt'a hafif buzlu cam (19 Ara 2026, Ali: "Çok düz ya", "Cam efekti olabilir aslında").

Windows camı kabul edince (``data-desktop-glass="on"``) yalnız sayfa zemini ve kenar çubuğu
biraz saydamlaşır; masaüstü belli belirsiz görünür. Kartlar, balonlar ve yazı alanları opak kalır.
Pencerenin cam tonu Kâğıt'ın görünüm tercihini (``appearance``) izler, eski ``theme`` anahtarını değil.
"""
import inspect
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import ui_preferences
from tests.test_ui_shell import NODE, run_node
from ui.app.styles import APP_CSS
from ui.app.tokens import TOKENS_CSS

ROOT = Path(__file__).resolve().parents[1]
GLASS = 'html[data-desktop-glass="on"]'


def block(css: str, selector: str) -> str:
    return css.split(selector + "{", 1)[1].split("}", 1)[0]


def alphas(declarations: str, name: str) -> list[float]:
    match = re.search(r"--" + name + r":rgba\((\d+),(\d+),(\d+),([\d.]+)\)", declarations)
    return [float(match.group(4))] if match else []


class TintTests(unittest.TestCase):
    """Bilinen Kâğıt kusuru: açık Kâğıt'ta başlık çubuğu/cam koyu kalıyordu (eski "theme" okunuyordu)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "ui-preferences.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_glass_tint_follows_kagit_appearance_not_old_theme(self):
        ui_preferences.save_ui_preference("theme", "dark", self.path)  # eski arayüzden kalan tercih
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=False):
            self.assertFalse(ui_preferences.window_is_dark(self.path))
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=True):
            self.assertTrue(ui_preferences.window_is_dark(self.path))
        ui_preferences.save_ui_preference("appearance", "light", self.path)
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=True):
            self.assertFalse(ui_preferences.window_is_dark(self.path))
        ui_preferences.save_ui_preference("appearance", "dark", self.path)
        with patch.object(ui_preferences, "windows_prefers_dark", return_value=False):
            self.assertTrue(ui_preferences.window_is_dark(self.path))

    def test_window_turns_glass_on_with_the_kagit_tint(self):
        import gui
        source = inspect.getsource(gui.SpeSUI)
        turn_on = source[source.index("def _turn_on_desktop_glass"):source.index("def run(self)")]
        self.assertNotIn('["theme"]', turn_on)
        self.assertIn("window_is_dark()", turn_on)
        self.assertIn("if enable_on_form(self._window.native, dark", turn_on)
        self.assertIn("self._api._glass_refresh = self._refresh_desktop_glass", source)


class RefreshTests(unittest.TestCase):
    def test_bridge_refresh_reports_only_what_the_window_did(self):
        import gui
        api = gui.Api.__new__(gui.Api)
        self.assertEqual(api.refresh_window_glass(), {"status": "ok", "data": False})
        api._glass_refresh = lambda: True
        self.assertEqual(api.refresh_window_glass(), {"status": "ok", "data": True})

        def broken():
            raise OSError("dwm")
        api._glass_refresh = broken
        self.assertEqual(api.refresh_window_glass(), {"status": "ok", "data": False})

    @unittest.skipUnless(NODE, "node gerekli")
    def test_page_asks_for_a_new_tint_only_when_glass_is_on(self):
        r = run_node(
            "const calls=[]; window.pywebview={api:{refresh_window_glass(){calls.push(1);"
            "return {status:'ok',data:true};}}};"
            "await SpeS.refreshGlass(); const before=calls.length;"
            "document.documentElement.dataset.desktopGlass='on'; await SpeS.refreshGlass();"
            "return [before, calls.length];")
        self.assertEqual(r, [0, 1])

    def test_appearance_change_and_windows_theme_change_refresh_the_tint(self):
        from ui.app.app_js import APPLICATION_JS
        self.assertIn("'Görünüm kaydedildi.').then(function () { SpeS.refreshGlass(); readSettings(); })",
                      APPLICATION_JS)
        self.assertIn("matchMedia('(prefers-color-scheme: dark)')", APPLICATION_JS)


class GroundTests(unittest.TestCase):
    def test_default_page_stays_opaque(self):
        self.assertIn("background:var(--ground,var(--bg))", block(APP_CSS, "\nbody"))
        self.assertIn("background:var(--side-ground,var(--side))", block(APP_CSS, "\n#side"))
        root = block(TOKENS_CSS, ":root")
        self.assertNotIn("--ground", root)
        self.assertNotIn("--side-ground", root)

    def test_glass_thins_only_the_ground_and_side_bar_in_both_themes(self):
        light = block(TOKENS_CSS, GLASS)
        dark = block(TOKENS_CSS, GLASS + '[data-theme="dark"]')
        system_dark = TOKENS_CSS.split("@media (prefers-color-scheme:dark){" + GLASS + '[data-theme="system"]{', 1)[1]
        system_dark = system_dark.split("}", 1)[0]
        self.assertEqual(dark, system_dark)
        for declarations in (light, dark):
            for name in ("ground", "side-ground"):
                with self.subTest(name=name, block=declarations[:30]):
                    found = alphas(declarations, name)
                    self.assertEqual(len(found), 1)
                    # Hafif: masaüstü belli belirsiz; yazı okunaklı kalsın diye zemin çoğunlukla dolu.
                    self.assertTrue(0.7 <= found[0] <= 0.9, found)
            for kept in ("--bg:", "--panel:", "--raised:", "--bubble:", "--ink:"):
                self.assertNotIn(kept, declarations)

    def test_narrow_window_drawer_stays_solid_over_messages(self):
        self.assertIn("body.side-open #side{", APP_CSS)
        self.assertIn("background:var(--side)}", APP_CSS.split("body.side-open #side{", 1)[1].split("\n", 1)[0])

    def test_reduced_transparency_keeps_the_page_solid(self):
        rule = TOKENS_CSS.split("@media (prefers-reduced-transparency:reduce){", 1)[1].split("}", 1)[0]
        self.assertIn(GLASS, rule)
        self.assertIn("--ground:var(--bg)", rule)
        self.assertIn("--side-ground:var(--side)", rule)


if __name__ == "__main__":
    unittest.main()
