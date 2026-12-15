"""Build only SpeS's Antigravity guard helper (build/desktop-helper/SpeSDesktopMCP.exe).

For a SpeS that runs from source. Needs the PyInstaller from requirements-dev.txt;
installs nothing. The full package is still built with build.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.source_helper import SOURCE_HELPER, build, missing_message  # noqa: E402


def main() -> int:
    try:
        __import__("PyInstaller")
    except ImportError:
        print("PyInstaller yok. Önce: .\\.venv\\Scripts\\python.exe -m pip install -r requirements-dev.txt")
        return 2
    try:
        path = build()
    except Exception as exc:
        print(missing_message(str(exc)))
        return 1
    print("Hazır:", path if path else SOURCE_HELPER)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
