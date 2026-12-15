"""The guard helper for a SpeS that runs from source (not the packaged SpeS.exe).

Antigravity's chat, project-read and operator runs refuse to start without the
PreToolUse guard exe (SpeSDesktopMCP.exe). The packaged SpeS ships it; a source
checkout only has it after ``build.py``. On a fresh source install (second PC,
15 Dec) every Eos message in team chat therefore failed with "ANTIGRAVITY işlemi
tamamlayamadı" while Antigravity itself was logged in.

This module builds that one helper from SpeS's own ``core/desktop_mcp.py`` with
the PyInstaller the developer setup already installed (requirements-dev.txt).
It never installs anything: without PyInstaller it explains the one command.
The guard's own rules are unchanged; only where its exe comes from.
"""
from __future__ import annotations

import importlib.util
import logging
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from core.helper_command import mcp_command

ROOT = Path(__file__).resolve().parents[1]
SOURCE_HELPER = ROOT / "build" / "desktop-helper" / "SpeSDesktopMCP.exe"
BUILD_TIMEOUT_SECONDS = 600
BUILD_COMMAND = r".\.venv\Scripts\python.exe -B scripts/build_helper.py"

_LOCK = threading.Lock()
_failure = ""

log = logging.getLogger(__name__)


class HelperMissing(RuntimeError):
    """The guard exe is not there and could not be built here."""


def missing_message(reason: str = "") -> str:
    text = ("Eos'un (Antigravity) güvenlik yardımcısı bu kaynak kurulumunda yok, bu yüzden "
            "Antigravity güvenle başlatılamadı. SpeS klasöründe bir kez şunu çalıştırın: "
            f"{BUILD_COMMAND}")
    return text + (f" (Neden: {reason})" if reason else "")


def can_build() -> bool:
    """Only a Windows source run with PyInstaller already installed; never a package, never pip."""
    if getattr(sys, "frozen", False) or os.name != "nt":
        return False
    try:
        return importlib.util.find_spec("PyInstaller") is not None
    except (ImportError, ValueError):
        return False


def build(*, target: Path | None = None, timeout: int = BUILD_TIMEOUT_SECONDS, run=None) -> Path:
    """Build the helper exactly as build.py does, into ``build/desktop-helper``."""
    target = Path(target or SOURCE_HELPER)
    with tempfile.TemporaryDirectory(prefix="spes-helper-build-") as work:
        command = [sys.executable, "-B", "-m", "PyInstaller", "--noconfirm", "--onefile", "--console",
                   "--name", target.stem, "--distpath", str(target.parent),
                   "--workpath", str(Path(work) / "work"), "--specpath", str(Path(work) / "spec"),
                   str(ROOT / "core" / "desktop_mcp.py")]
        env = os.environ.copy()
        env["PYINSTALLER_CONFIG_DIR"] = str(Path(work) / "cache")
        done = (run or subprocess.run)(command, cwd=str(ROOT), env=env, capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=timeout,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
        if done.returncode != 0 or not target.is_file():
            tail = (done.stderr or done.stdout or "").strip().splitlines()[-1:] or ["PyInstaller başarısız"]
            raise HelperMissing(tail[0][:200])  # the reason only; callers word the message
    _forget_own_hashes()
    return target


def ensure_built(*, run=None) -> Path | None:
    """The source helper, built once if it is missing and can be built here; else None."""
    global _failure
    with _LOCK:
        if SOURCE_HELPER.is_file():
            return SOURCE_HELPER
        if _failure or not can_build():
            return None
        try:
            return build(run=run)
        except Exception as exc:  # remembered: one failed build is not retried for every message
            _failure = str(exc)
            log.warning("Source guard helper build failed: %s", exc)
            return None


def guard_helper(command=None, *, run=None) -> Path:
    """The exe to copy beside an Antigravity hook: the packaged one, or the source build."""
    command = mcp_command() if command is None else command
    if len(command) == 1:
        return Path(command[0])
    helper = ensure_built(run=run)
    if helper is not None:
        return helper
    reason = _failure or ("" if can_build() else "PyInstaller bu Python ortamında kurulu değil")
    raise HelperMissing(missing_message(reason))


def prepare_in_background() -> threading.Thread | None:
    """At start-up: build the missing source helper before the first Eos message needs it."""
    if SOURCE_HELPER.is_file() or not can_build():
        return None
    thread = threading.Thread(target=ensure_built, name="spes-source-helper", daemon=True)
    thread.start()
    return thread


def _forget_own_hashes():
    """Security watch recognises the guard by its SHA-256; a new build must be re-read."""
    try:
        from core.security_watch import SecurityWatch
        SecurityWatch._own_hashes = None
    except Exception:
        pass
