"""Appearance preferences for the desktop window. No task, permission or account data."""
import os
import threading
from pathlib import Path

from core.atomic_json import atomic_write_json, load_json
from core.app_paths import local_home

DEFAULTS = {"theme": "dark", "crystal": "citrine", "appearance": "system"}  # Kâğıt: Windows temasına uyar
_SAVE_LOCK = threading.Lock()  # pywebview runs each API call on its own thread.
ALLOWED = {"theme": ("dark", "light", "system"), "crystal": ("rose", "citrine", "amethyst", "smoky"),
           # Kâğıt arayüzünün görünümü; eski "theme" anahtarı yeni arayüzde okunmaz.
           "appearance": ("light", "dark", "system")}


def preferences_path() -> Path:
    return local_home() / "ui-preferences.json"  # folder name kept: holds saved preferences


def load_ui_preferences(path=None) -> dict:
    stored = load_json(path or preferences_path(), {})
    stored = stored if isinstance(stored, dict) else {}
    return {key: stored.get(key) if stored.get(key) in ALLOWED[key] else DEFAULTS[key] for key in DEFAULTS}


def save_ui_preference(key: str, value: str, path=None) -> dict:
    if key not in ALLOWED or value not in ALLOWED[key]:
        raise ValueError("Bilinmeyen görünüm tercihi")
    target = Path(path or preferences_path())
    with _SAVE_LOCK:
        current = load_ui_preferences(target)
        current[key] = value
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(target, current)
    return current


def apply_to_document(html: str, path=None) -> str:
    """Set the theme before first paint so the window never flashes the wrong colours."""
    prefs = load_ui_preferences(path)
    return html.replace('<html lang="tr">', f'<html lang="tr" data-theme="{prefs["appearance"]}">', 1)


def windows_prefers_dark() -> bool:
    """Windows uygulama teması koyu mu (HKCU AppsUseLightTheme = 0). Okunamazsa açık sayılır; yalnız okur."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return int(value) == 0
    except (ImportError, OSError, ValueError):
        return False


def window_is_dark(path=None) -> bool:
    """Kâğıt koyu mu çiziliyor: görünüm tercihi, sistem modunda Windows teması. Eski "theme" okunmaz."""
    appearance = load_ui_preferences(path)["appearance"]
    return appearance == "dark" or (appearance == "system" and windows_prefers_dark())


def window_background(path=None) -> str:
    """İlk boyamadan önceki pencere rengi; sistem modunda Windows temasına göre (Kâğıt zemini)."""
    return "#1a1815" if window_is_dark(path) else "#f6f1e7"
