"""Desktop glass: let the Windows desktop show, blurred, behind the SpeS window.

14 Dec 2026 (Ali): the frosted panels only blurred SpeS's own colour wash, so the
window looked solid ("şeffaflık masaüstüne girmiyor"). On Windows 11 22H2 and
newer SpeS asks Windows for the acrylic backdrop; on Windows 10 (and the first
Windows 11) it asks for the older blur-behind glass. Only when Windows says yes
does the page let its own background thin out. When anything fails, the window
stays exactly as before. Looks only: no task,
permission or account data, and nothing here can stop or start work.
"""
import ctypes
import os
import sys

MIN_BUILD = 10240  # Windows 10: SetWindowCompositionAttribute
ACRYLIC_BUILD = 22621  # Windows 11 22H2: DWMWA_SYSTEMBACKDROP_TYPE
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_TRANSIENTWINDOW = 3  # acrylic: the desktop behind, blurred
WCA_ACCENT_POLICY = 19
# Blur-behind, not Windows 10's acrylic accent: that one lags while the window is dragged.
ACCENT_ENABLE_BLURBEHIND = 3
OFF_VALUES = {"0", "off", "false", "no", "kapali", "kapalı"}


def windows_build() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except (AttributeError, ValueError):
        return 0


def transparency_effects_on() -> bool:
    """Windows' own Settings > Personalisation > Colours > Transparency effects (missing counts as on).

    With it off Windows draws the glass as a flat colour, so SpeS keeps its own look instead.
    """
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            value, _ = winreg.QueryValueEx(key, "EnableTransparency")
        return int(value) != 0
    except (OSError, ValueError, TypeError):
        return True


def glass_mode(environ=None, build=None, transparency=None) -> str | None:
    """"acrylic" (Windows 11 22H2+), "blur" (Windows 10 and Windows 11 21H2) or None (off)."""
    environ = os.environ if environ is None else environ
    if str(environ.get("SPES_DESKTOP_GLASS", "")).strip().casefold() in OFF_VALUES:
        return None
    if not (transparency_effects_on() if transparency is None else transparency):
        return None
    build = windows_build() if build is None else build
    forced = str(environ.get("SPES_DESKTOP_GLASS", "")).strip().casefold()
    if forced == "blur" and build >= MIN_BUILD:
        return "blur"  # the Windows 10 glass, also on Windows 11 (for checking it)
    if build >= ACRYLIC_BUILD:
        return "acrylic"
    return "blur" if build >= MIN_BUILD else None


def desktop_glass_wanted(environ=None, build=None, transparency=None) -> bool:
    """True when this Windows can blur the desktop behind the window and nobody turned it off."""
    return glass_mode(environ, build, transparency) is not None


class _Margins(ctypes.Structure):
    _fields_ = [("cxLeftWidth", ctypes.c_int), ("cxRightWidth", ctypes.c_int),
                ("cyTopHeight", ctypes.c_int), ("cyBottomHeight", ctypes.c_int)]


def _extend_frame(dwmapi, handle) -> bool:
    """The whole client area becomes "frame", so the glass shows wherever the window paints black."""
    margins = _Margins(-1, -1, -1, -1)
    return dwmapi.DwmExtendFrameIntoClientArea(handle, ctypes.byref(margins)) == 0


def apply_backdrop(hwnd: int, dark: bool = True, dwmapi=None) -> bool:
    """Windows 11 22H2+: ask for the acrylic backdrop; True only when Windows said yes."""
    import ctypes

    if not hwnd:
        return False
    if dwmapi is None:
        dwmapi = ctypes.windll.dwmapi
    handle = ctypes.c_void_p(int(hwnd))

    def set_attribute(attribute, value):
        data = ctypes.c_int(value)
        return dwmapi.DwmSetWindowAttribute(handle, attribute, ctypes.byref(data), ctypes.sizeof(data)) == 0

    if not _extend_frame(dwmapi, handle):
        return False
    set_attribute(DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)  # tint only; not required
    return set_attribute(DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_TRANSIENTWINDOW)


def apply_blur_behind(hwnd: int, dark: bool = True, user32=None, dwmapi=None) -> bool:
    """Windows 10: the older blur-behind glass (SetWindowCompositionAttribute); True on success."""
    import ctypes

    class AccentPolicy(ctypes.Structure):
        _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                    ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

    class CompositionData(ctypes.Structure):
        _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]

    if not hwnd:
        return False
    if user32 is None:
        user32 = ctypes.windll.user32
    if dwmapi is None:
        dwmapi = ctypes.windll.dwmapi
    handle = ctypes.c_void_p(int(hwnd))
    if not _extend_frame(dwmapi, handle):
        return False
    setter = getattr(user32, "SetWindowCompositionAttribute", None)
    if setter is None:
        return False
    # GradientColor is AABBGGRR; the page adds its own tint, so this one stays light.
    accent = AccentPolicy(ACCENT_ENABLE_BLURBEHIND, 2, 0x40101010 if dark else 0x40F0F0F0, 0)
    data = CompositionData(WCA_ACCENT_POLICY, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p),
                           ctypes.sizeof(accent))
    return bool(setter(handle, ctypes.byref(data)))


def apply_glass(hwnd: int, mode: str | None, dark: bool = True) -> bool:
    if mode == "acrylic":
        # A Windows 11 that refuses the backdrop can still give the Windows 10 glass.
        return apply_backdrop(hwnd, dark) or apply_blur_behind(hwnd, dark)
    if mode == "blur":
        return apply_blur_behind(hwnd, dark)
    return False


def enable_on_form(form, dark: bool = True, mode: str | None = None) -> bool:
    """pywebview's WinForms window: paint nothing behind the page, then ask for the backdrop.

    Runs on the window's own thread. A black form background is what Windows treats
    as "frame" inside an extended frame, so the glass shows through it.
    """
    from System import Func, Type  # pythonnet, present with pywebview on Windows
    from System.Drawing import Color

    result = {"ok": False}

    def _apply():
        form.BackColor = Color.Black
        result["ok"] = apply_glass(int(form.Handle.ToInt64()), mode or glass_mode(), dark)

    if form.InvokeRequired:
        form.Invoke(Func[Type](_apply))
    else:
        _apply()
    return bool(result["ok"])


# The page turns its own background down only after Windows said yes (see gui.SpeSUI).
MARK_PAGE_JS = "document.documentElement.dataset.desktopGlass = 'on';"
