"""Desktop glass (14 Dec 2026, Ali: "şeffaflık masaüstüne girmiyor")."""
import ctypes
import inspect
import unittest
from pathlib import Path

from core import window_glass as wg

ROOT = Path(__file__).resolve().parents[1]


class FakeDwm:
    def __init__(self, extend=0, backdrop=0):
        self.extend, self.backdrop, self.calls = extend, backdrop, []

    def DwmExtendFrameIntoClientArea(self, hwnd, margins):
        m = ctypes.cast(margins, ctypes.POINTER(ctypes.c_int * 4)).contents
        self.calls.append(("extend", hwnd.value, list(m)))
        return self.extend

    def DwmSetWindowAttribute(self, hwnd, attribute, data, size):
        value = ctypes.cast(data, ctypes.POINTER(ctypes.c_int)).contents.value
        self.calls.append(("attr", attribute, value, size))
        return self.backdrop if attribute == wg.DWMWA_SYSTEMBACKDROP_TYPE else 0


class FakeUser32:
    def __init__(self, ok=1):
        self.ok, self.calls = ok, []

    def SetWindowCompositionAttribute(self, hwnd, data):
        class Data(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]
        d = ctypes.cast(data, ctypes.POINTER(Data)).contents
        accent = ctypes.cast(d.Data, ctypes.POINTER(ctypes.c_int * 2)).contents
        self.calls.append((hwnd.value, d.Attribute, accent[0]))
        return self.ok


class WantedTests(unittest.TestCase):
    def test_windows_11_gets_acrylic_and_windows_10_the_blur_glass(self):
        self.assertEqual(wg.glass_mode({}, transparency=True, build=22621), "acrylic")
        self.assertEqual(wg.glass_mode({}, transparency=True, build=26100), "acrylic")
        self.assertEqual(wg.glass_mode({}, transparency=True, build=22000), "blur")
        self.assertEqual(wg.glass_mode({}, transparency=True, build=19045), "blur")
        self.assertIsNone(wg.glass_mode({}, transparency=True, build=9600))
        self.assertIsNone(wg.glass_mode({}, transparency=True, build=0))
        self.assertTrue(wg.desktop_glass_wanted({}, build=19045, transparency=True))
        self.assertEqual(wg.glass_mode({"SPES_DESKTOP_GLASS": "blur"}, build=26100, transparency=True), "blur")

    def test_windows_transparency_effects_off_keeps_the_solid_window(self):
        """CI 14 Dec: with that setting off Windows drew the glass as flat grey or black."""
        self.assertIsNone(wg.glass_mode({}, build=26100, transparency=False))
        self.assertIsNone(wg.glass_mode({}, build=19045, transparency=False))

    def test_can_be_turned_off(self):
        for value in ("0", "off", "KAPALI", "false"):
            with self.subTest(value=value):
                self.assertFalse(wg.desktop_glass_wanted({"SPES_DESKTOP_GLASS": value}, build=26100, transparency=True))


class BackdropTests(unittest.TestCase):
    def test_asks_for_the_acrylic_backdrop_over_the_whole_window(self):
        dwm = FakeDwm()
        self.assertTrue(wg.apply_backdrop(1234, dark=True, dwmapi=dwm))
        self.assertEqual(dwm.calls[0], ("extend", 1234, [-1, -1, -1, -1]))
        self.assertIn(("attr", wg.DWMWA_USE_IMMERSIVE_DARK_MODE, 1, 4), dwm.calls)
        self.assertEqual(dwm.calls[-1], ("attr", wg.DWMWA_SYSTEMBACKDROP_TYPE, wg.DWMSBT_TRANSIENTWINDOW, 4))

    def test_windows_10_asks_for_blur_behind_not_the_laggy_acrylic_accent(self):
        dwm, user32 = FakeDwm(), FakeUser32()
        self.assertTrue(wg.apply_blur_behind(1234, dwmapi=dwm, user32=user32))
        self.assertEqual(dwm.calls[0], ("extend", 1234, [-1, -1, -1, -1]))
        self.assertEqual(user32.calls, [(1234, wg.WCA_ACCENT_POLICY, wg.ACCENT_ENABLE_BLURBEHIND)])
        self.assertEqual(wg.ACCENT_ENABLE_BLURBEHIND, 3)

    def test_any_refusal_leaves_the_page_solid(self):
        self.assertFalse(wg.apply_backdrop(1234, dwmapi=FakeDwm(extend=-2147467259)))
        self.assertFalse(wg.apply_backdrop(1234, dwmapi=FakeDwm(backdrop=-2147024809)))
        self.assertFalse(wg.apply_backdrop(0, dwmapi=FakeDwm()))
        self.assertFalse(wg.apply_blur_behind(1234, dwmapi=FakeDwm(), user32=FakeUser32(ok=0)))
        self.assertFalse(wg.apply_blur_behind(1234, dwmapi=FakeDwm(), user32=object()))
        self.assertFalse(wg.apply_glass(1234, None))


class WiringTests(unittest.TestCase):
    def test_window_is_transparent_only_when_wanted_and_page_marked_only_after_success(self):
        source = (ROOT / "gui.py").read_text(encoding="utf-8")
        body = source[source.index("class SpeSUI"):]
        self.assertIn("transparent=self._desktop_glass", body)
        self.assertIn("if self._desktop_glass:\n            self._window.events.loaded += self._turn_on_desktop_glass", body)
        turn_on = body[body.index("def _turn_on_desktop_glass"):body.index("def run(self)")]
        self.assertIn("if enable_on_form(self._window.native, dark):\n                self._window.evaluate_js(MARK_PAGE_JS)", turn_on)
        self.assertIn("except Exception", turn_on)

    def test_page_thins_its_ground_only_when_marked(self):
        css = (ROOT / "assets" / "workspace.css").read_text(encoding="utf-8")
        glass = css[css.index("Desktop glass (14 Dec 2026"):]
        rules = [line for line in glass.splitlines() if "{" in line and not line.lstrip().startswith(("/*", "@media"))]
        self.assertTrue(rules)
        for line in rules:
            with self.subTest(line=line):
                self.assertIn(':root[data-desktop-glass="on"]', line)
        self.assertIn("color-mix(in oklab, var(--bg) 58%, transparent)", glass)
        self.assertIn("@media (prefers-reduced-transparency: reduce)", glass)
        self.assertEqual(wg.MARK_PAGE_JS, "document.documentElement.dataset.desktopGlass = 'on';")

    def test_form_gets_a_black_ground_on_its_own_thread(self):
        source = inspect.getsource(wg.enable_on_form)
        self.assertIn("form.BackColor = Color.Black", source)
        self.assertIn("form.Invoke(Func[Type](_apply))", source)


if __name__ == "__main__":
    unittest.main()
