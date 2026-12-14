"""Picture of the real pywebview window over a bright desktop, to see whether the desktop shows through.

Why (14 Dec 2026, Ali): "şeffaflık masaüstüne girmiyor". The headless screenshots
(scripts/ui_screenshot.py) cannot show what is behind a window, so this one opens a
colourful full-screen backdrop, puts the SpeS page in a real window on top with the
desktop glass on (core/window_glass.py), and grabs the whole screen. Windows only.
Sample data only; nothing here talks to the host, the agents or the network.

    python -B scripts/desktop_glass_shot.py --out ui-shots --mode acrylic|blur|off

It is a viewing aid, not a test.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BACKDROP = r"""
import tkinter as tk
root = tk.Tk(); root.attributes('-fullscreen', True)
canvas = tk.Canvas(root, highlightthickness=0); canvas.pack(fill='both', expand=True)
w, h = root.winfo_screenwidth(), root.winfo_screenheight()
for i, colour in enumerate(['#e63946', '#f4a261', '#2a9d8f', '#457b9d', '#e9c46a', '#8338ec']):
    canvas.create_rectangle(i * w / 6, 0, (i + 1) * w / 6, h, fill=colour, width=0)
canvas.create_text(w / 2, h / 2, text='MASAUSTU', fill='white', font=('Segoe UI', 110, 'bold'))
root.after(90000, root.destroy); root.mainloop()
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="ui-shots")
    parser.add_argument("--mode", choices=("acrylic", "blur", "off"), default="acrylic")
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        print("Windows only", file=sys.stderr)
        return 2
    os.environ["SPES_DESKTOP_GLASS"] = {"off": "0", "blur": "blur", "acrylic": ""}[args.mode]

    import webview
    import gui
    from core.window_glass import MARK_PAGE_JS, enable_on_form, glass_mode, transparency_effects_on, windows_build
    from scripts.ui_screenshot import build_page, sample_data

    mode = glass_mode()
    print(f"Windows build {windows_build()}, transparency effects {transparency_effects_on()}, "
          f"asked {args.mode}, glass mode {mode}")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    page = out / "desktop-glass.html"
    page.write_text(build_page(gui._HTML, sample_data(time.time())), encoding="utf-8")

    backdrop = subprocess.Popen([sys.executable, "-c", BACKDROP])
    time.sleep(4)
    window = webview.create_window("SpeS", url=page.as_uri(), width=1100, height=680, x=120, y=90,
                                   frameless=True, on_top=True, transparent=mode is not None,
                                   background_color="#121416")
    result = {"glass": None}

    def on_loaded():
        if mode is None:
            return
        try:
            result["glass"] = enable_on_form(window.native, True, mode)
            if result["glass"]:
                window.evaluate_js(MARK_PAGE_JS)
        except Exception as exc:  # reported, never hidden
            result["glass"] = f"error: {exc!r}"

    window.events.loaded += on_loaded

    def shoot():
        time.sleep(10)
        try:
            from PIL import ImageGrab
            shot = out / f"desktop-glass-{args.mode}.png"
            ImageGrab.grab().save(shot)
            print(shot)
        finally:
            window.destroy()

    threading.Thread(target=shoot, daemon=True).start()
    webview.start()
    backdrop.kill()
    print(f"glass applied: {result['glass']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
