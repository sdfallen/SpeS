"""Render the real SpeS window with sample data and save screenshots (headless Chrome/Edge).

Why (13 Dec 2026, Ali): the main screen was approved as a mockup, then the code shipped
without anyone seeing the real window, and it still looked like the old one. This script
loads the same HTML the desktop window shows (gui._HTML), answers the window's bridge
calls with fixed sample data instead of the SpeS host, and lets a headless browser take
a picture. Nothing here talks to the host, the agents or the network.

    python -B scripts/ui_screenshot.py --out ui-shots

It writes one PNG per size and prints their paths. It is a viewing aid, not a test.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SIZES = ((1366, 768), (1145, 720))


def find_browser() -> str | None:
    env = os.environ.get("SPES_SCREENSHOT_BROWSER")
    if env and Path(env).is_file():
        return env
    candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / r"Google\Chrome\Application\chrome.exe",
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def sample_data(now: float) -> dict:
    """What the host would answer for a project chat with three old security warnings."""
    hour = 3600
    alert_text = (
        "Güvenlik uyarısı (Orta): Geçici (Temp) klasöründen imzasız program çalıştı. "
        "old-uninstaller.exe (PID 3704) şuradan başladı: C:\\Users\\ali\\AppData\\Local\\Temp\\nsdA4E.tmp\\old-uninstaller.exe. "
        "İmza: imzasız. Neden: Kötü amaçlı yazılımların sık kullandığı bir yol; yayımcısı belli değil."
    )
    messages = [
        {"id": f"sec{i}", "role": "assistant", "sender": "antigravity", "content": alert_text,
         "timestamp": now - (30 - i) * hour, "status": "completed",
         "metadata": {"security_alert": {"id": f"a{i}", "severity": "medium", "expires": now - 20 * hour,
                                         "actions": ["stop", "quarantine", "ignore"]}}}
        for i in range(1, 4)
    ]
    messages += [
        {"id": "u1", "role": "user", "sender": "user", "content": "Bana basit bir hesap makinesi programı yap.",
         "timestamp": now - 300, "status": "completed", "metadata": {}},
        {"id": "b1", "role": "assistant", "sender": "antigravity", "status": "running", "timestamp": now - 240,
         "content": "Tamam. Önce kısa bir plan çıkardım, şimdi yazıyorum. Bitince kendim deneyip sonucu söyleyeceğim.",
         "metadata": {"agent": "antigravity", "status": "running"}},
    ]
    # 14 Dec (design picture): Eos is at work, its steps in the timed step card.
    steps = [
        {"now": "Plan çıkarıyor", "done": "Planı çıkardı", "kind": "plan", "at": now - 230},
        {"now": "hesap.py dosyasını yazıyor", "done": "hesap.py dosyasını yazdı", "kind": "write", "at": now - 170},
        {"now": "Dört işlem için testleri yazıyor", "done": "Dört işlem için testleri yazdı", "kind": "write", "at": now - 110},
        {"now": "Testleri çalıştırıyor", "done": "Testleri çalıştırdı", "kind": "command", "at": now - 20},
    ]
    progress = {"antigravity": {"message_id": "b1", "status": "running", "activity": "Komut çalıştırıyor: python -m pytest -q",
                                "activity_kind": "command", "activity_now": "Testleri çalıştırıyor",
                                "activity_step_live": True, "activity_steps": steps,
                                "activity_trail": [], "activity_trail_kinds": []}}
    conversation = {"id": "c1", "title": "Hesap makinesi programı", "space": "work", "agent": "antigravity",
                    "project_id": "calc", "permission_level": "full", "messages": messages, "models": {}}
    conversations = [
        {"id": "c1", "title": "Hesap makinesi programı", "project_id": "calc", "space": "work", "updated_at": now - 240},
        {"id": "c2", "title": "Faturaları Excel'e topla", "project_id": "calc", "space": "work", "updated_at": now - 5 * hour},
        {"id": "c3", "title": "Projeyi özetle", "project_id": "calc", "space": "work", "updated_at": now - 26 * hour},
    ]
    return {
        "chat_status": {"status": "ok", "data": {
            "preferences": {"response_detail": "short", "permission_level": "full"},
            "projects": [{"id": "calc", "name": "Hesap makinesi", "path": "C:\\Projeler\\hesap"}],
            "conversations": conversations, "active_conversation": conversation, "agents": {},
            "active_turn": {"status": "running", "conversation_id": "c1", "message_id": "b1"},
            # Notices Ali saw over the chat (14 Dec); they now wait in the tray under the bell.
            "environment_health": {"status": "warn", "diagnostics": {"age_seconds": 5}, "checks": [
                {"id": "python", "status": "warn", "summary_tr": "Python için Microsoft Store kısayolu bulundu.",
                 "fix_tr": "Python'u python.org sitesinden kurun."}]},
            "resume_card": {"job_id": "j1", "goal": "Faturaları Excel'e topla", "done_count": 2, "total_count": 5,
                            "next_step": {"title": "Tabloyu biçimlendir"}, "can_resume": True,
                            "project_name": "Hesap makinesi", "conversation_title": "Faturaları Excel'e topla",
                            "conversation_id": "c2"},
            "security_banner": {"visible": True, "conversation_id": "c3", "count": 1,
                                "latest": {"title": "İmzasız bir program açılışa eklendi"}}}},
        "chat_poll": {"status": "ok", "data": {"active": True, "agent_progress": progress, "messages": messages,
                                               "metadata": {"progress_step": "Eos çalışıyor"}}},
        "agent_limits": {"status": "ok", "data": {
            "codex": {"five_hour": 41, "week": 6, "resets_at": now + 2 * hour, "week_resets_at": now + 5 * 24 * hour,
                      "source": "codex-session", "state": "ok"},
            "claude": {"five_hour": 10, "week": 9, "resets_at": now + 3 * hour, "week_resets_at": now + 2 * 24 * hour,
                       "source": "claude-stream", "state": "ok"},
            "antigravity": {"source": "unavailable", "state": "unknown"}}},
        "onboarding_status": {"status": "ok", "data": {"needs_setup": False, "providers": {
            name: {"installed": True, "configured": True, "ready": True} for name in ("codex", "claude", "gemini")}}},
        "desktop_task_status": {"status": "ok", "data": {
            "code": "normal", "label": "Normal sohbet", "stop_ref": None,
            "detail": "Dosya erişimi ayrı; masaüstü kontrolü görev onayı gerektirir."}},
        # A list, as the real app sends; the empty-object fallback stopped the poll before chat_status.
        "ui_events": {"status": "ok", "data": []},
        "ping": {"online": True, "health": {}},
        "ui_preferences": {"status": "ok", "data": {"theme": "dark", "crystal": "rose"}},
    }


STUB = """<script>
(() => {
  const answers = __ANSWERS__;
  const fallback = {status: 'ok', data: {}};
  window.pywebview = {api: new Proxy({}, {get: (_, name) => async () =>
    JSON.parse(JSON.stringify(answers[name] || fallback))})};
  window.__spesScreenshot = true;
})();
</script>
"""

READY = """<script>
setTimeout(() => {
  document.querySelectorAll('.signature-intro, .intro-overlay, #introOverlay').forEach(el => el.remove());
  window.dispatchEvent(new Event('pywebviewready'));
}, 30);
// One picture with the notice tray open (?open=notices).
if (location.search.includes('open=notices')) {
  setTimeout(() => document.getElementById('btnNotices')?.click(), 3000);
}
</script>
"""


def build_page(html: str, answers: dict) -> str:
    stub = STUB.replace("__ANSWERS__", json.dumps(answers, ensure_ascii=False))
    first_script = html.index("<script")
    html = html[:first_script] + stub + html[first_script:]
    end = html.rindex("</body>")
    return html[:end] + READY + html[end:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="ui-shots", help="folder for the PNG files")
    parser.add_argument("--html-only", action="store_true", help="write the page, take no pictures")
    args = parser.parse_args(argv)
    import gui  # imported late: needs the repository on sys.path

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    page = out / "spes-window.html"
    page.write_text(build_page(gui._HTML, sample_data(time.time())), encoding="utf-8")
    if args.html_only:
        print(page)
        return 0
    browser = find_browser()
    if not browser:
        print("No Chrome or Edge found; wrote only", page, file=sys.stderr)
        return 2
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for width, height, variant in [(w, h, "") for w, h in SIZES] + [(SIZES[0][0], SIZES[0][1], "notices")]:
        shot = out / (f"spes-{width}x{height}-{variant}.png" if variant else f"spes-{width}x{height}.png")
        url = page.as_uri() + (f"?open={variant}" if variant else "")
        with tempfile.TemporaryDirectory(prefix="spes-shot-", ignore_cleanup_errors=True) as prof:
            subprocess.run(
                [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                 "--disable-extensions", "--disable-background-networking", "--disable-sync",
                 "--disable-component-update", "--hide-scrollbars", "--mute-audio",
                 "--virtual-time-budget=6000", f"--window-size={width},{height}",
                 f"--user-data-dir={prof}", f"--screenshot={shot}", url],
                capture_output=True, timeout=120, creationflags=flags, check=False,
            )
        print(shot if shot.is_file() else f"missing: {shot}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
