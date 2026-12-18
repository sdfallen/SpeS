"""Short Turkish description of what an agent is doing right now, for the chat.

Reads only the provider run record SpeS already keeps (events). The text is a
display hint: it is never evidence, permission or a success claim. Commands are
shortened and paths reduced to their last part so the line cannot carry a whole
secret-bearing command line or a private folder structure.
"""
from __future__ import annotations

import re

TOOL_LABELS = {
    # SpeS MCP tools (both providers).
    "desktop_request_access": "Pencere erişimi istiyor",
    "desktop_focus": "Pencereyi öne alıyor",
    "desktop_observe": "Ekranı inceliyor",
    "desktop_act": "Pencerede işlem yapıyor",
    "desktop_act_steps": "Pencerede birkaç adımı art arda yapıyor",
    "desktop_verify": "Sonucu doğruluyor",
    "desktop_windows": "Açık pencerelere bakıyor",
    "task_context": "Görev durumunu okuyor",
    "task_wait": "Ekip arkadaşını bekliyor",
    "task_message": "Ekibe not yazıyor",
    "task_read_log": "Günlüğü okuyor",
    "jarvis_open_app": "Uygulama açıyor",
    "jarvis_input": "Klavyeyle yazıyor",
    "jarvis_media_web": "Web/medya işlemi yapıyor",
    "jarvis_system_info": "Sistem bilgisine bakıyor",
    # Antigravity built-in tools.
    "view_file": "Dosya okuyor",
    "read_file": "Dosya okuyor",
    "list_dir": "Klasörü inceliyor",
    "list_directory": "Klasörü inceliyor",
    "find_by_name": "Dosya arıyor",
    "grep_search": "Kodda arıyor",
    "codebase_search": "Kodda arıyor",
    "search_web": "Web'de arıyor",
    "read_url_content": "Web sayfası okuyor",
    "run_command": "Komut çalıştırıyor",
    "run_shell_command": "Komut çalıştırıyor",
    "write_to_file": "Dosya yazıyor",
    "replace_file_content": "Dosya düzenliyor",
    "multi_replace_file_content": "Dosya düzenliyor",
    # Image tools (Codex view_image / image generation, Antigravity image tools).
    "view_image": "Görsele bakıyor",
    "image_generation": "Görsel üretiyor",
    "generate_image": "Görsel üretiyor",
}
# 14 Dec: every activity also has a kind, so the chat can give each capability its own animation.
# The kind is display-only, like the text.
KINDS = ("think", "reply", "read", "search", "edit", "write", "command", "web_search", "web_fetch", "plan",
         "subagent", "image_gen", "image_view", "desktop", "team", "game", "tool")
_LABEL_KINDS = {
    "Dosya okuyor": "read", "Klasörü inceliyor": "read", "Dosya arıyor": "search", "Kodda arıyor": "search",
    "Web'de arıyor": "web_search", "Web sayfası okuyor": "web_fetch", "Komut çalıştırıyor": "command",
    "Dosya yazıyor": "write", "Dosya düzenliyor": "edit", "Görev durumunu okuyor": "team",
    "Ekip arkadaşını bekliyor": "team", "Ekibe not yazıyor": "team", "Günlüğü okuyor": "team",
    "Pencere erişimi istiyor": "desktop", "Pencereyi öne alıyor": "desktop", "Ekranı inceliyor": "desktop",
    "Pencerede işlem yapıyor": "desktop", "Sonucu doğruluyor": "desktop", "Açık pencerelere bakıyor": "desktop",
    "Uygulama açıyor": "desktop", "Klavyeyle yazıyor": "desktop", "Web/medya işlemi yapıyor": "desktop",
    "Sistem bilgisine bakıyor": "desktop", "Görsel üretiyor": "image_gen", "Görsele bakıyor": "image_view",
    "Plan çıkarıyor": "plan", "Yardımcı ajan çalıştırıyor": "subagent", "Arka planı izliyor": "command",
}
# Claude Code's built-in tools (14 Dec: Claude's activity was not shown before).
CLAUDE_TOOLS = {
    "Read": "Dosya okuyor", "Grep": "Kodda arıyor", "Glob": "Dosya arıyor", "LS": "Klasörü inceliyor",
    "Edit": "Dosya düzenliyor", "MultiEdit": "Dosya düzenliyor", "Write": "Dosya yazıyor",
    "NotebookEdit": "Dosya düzenliyor", "Bash": "Komut çalıştırıyor", "PowerShell": "Komut çalıştırıyor",
    "WebSearch": "Web'de arıyor", "WebFetch": "Web sayfası okuyor", "Agent": "Yardımcı ajan çalıştırıyor",
    "Task": "Yardımcı ajan çalıştırıyor", "TodoWrite": "Plan çıkarıyor", "TaskCreate": "Plan çıkarıyor",
    "TaskUpdate": "Plan çıkarıyor", "TaskList": "Plan çıkarıyor", "TaskGet": "Plan çıkarıyor",
    "TaskStop": "Arka planı izliyor", "TaskOutput": "Arka planı izliyor", "BashOutput": "Arka planı izliyor",
    "KillShell": "Arka planı izliyor", "Monitor": "Arka planı izliyor",
}
# Only a game engine's own program counts: the program a command (or a step joined with
# && ; |) starts, so `go run`, `cargo run` or a word like "love" in an argument stay plain.
_GAME_PROGRAM = re.compile(r"(godot[\w.-]*|unity(?:hub)?|unrealeditor[\w.-]*|love|rojo)(?:\.exe)?", re.I)


def _is_game_command(command) -> bool:
    for part in re.split(r"&&|\|\||[;|&]", str(command or "")):
        part = part.strip().lstrip("&").strip()
        if not part:
            continue
        if part[0] in "\"'":
            program = part[1:].split(part[0], 1)[0]
        else:
            program = part.split(None, 1)[0]
        name = re.split(r"[\\/]", program.strip())[-1]
        if _GAME_PROGRAM.fullmatch(name):
            return True
    return False


_PATH_KEYS = ("AbsolutePath", "TargetFile", "file_path", "path", "DirectoryPath", "SearchPath")
_QUERY_KEYS = ("Query", "query", "pattern", "Pattern", "description")
_SECRET = re.compile(r"(token|secret|password|api[_-]?key|authorization)\S*", re.I)


def _short(text, limit=44):
    text = _SECRET.sub("…", " ".join(str(text or "").split()))
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _leaf(path):
    parts = re.split(r"[\\/]+", str(path or "").strip())
    return _short(parts[-1] if parts and parts[-1] else "", 40)


def _with_detail(label, params):
    params = params if isinstance(params, dict) else {}
    for key in _PATH_KEYS:
        if params.get(key):
            return f"{label}: {_leaf(params[key])}"
    # The command before any "description": Claude's Bash input always carries a description,
    # and the plain step card reads the command itself (pytest -> "Testleri çalıştırıyor").
    command = params.get("CommandLine") or params.get("command")
    if command:
        return f"{label}: {_short(command)}"
    for key in _QUERY_KEYS:
        if params.get(key):
            return f"{label}: {_short(params[key], 32)}"
    url = params.get("url") or params.get("Url")
    if url:
        host = re.sub(r"^[a-z]+://", "", str(url), flags=re.I).split("/")[0].split("@")[-1]
        return f"{label}: {_short(host, 32)}"
    return label


def kind_of(text) -> str:
    """The animation kind for an activity line (display only)."""
    text = str(text or "")
    if text.startswith("Düşünüyor"):
        return "think"
    if text.startswith("Yanıt yazıyor"):
        return "reply"
    label = text.split(":", 1)[0].strip()
    if label in {"Komut çalıştırıyor", "Komut bitti"}:
        return "game" if _is_game_command(text.split(":", 1)[1] if ":" in text else "") else "command"
    return _LABEL_KINDS.get(label, "tool")


def _tool_label(name):
    name = str(name or "")
    if name in TOOL_LABELS:
        return TOOL_LABELS[name]
    # MCP tools arrive with a server prefix ("mcp_spes-desktop_desktop_act").
    for key in sorted(TOOL_LABELS, key=len, reverse=True):
        if name.endswith(("_" + key, "." + key, "/" + key)):
            return TOOL_LABELS[key]
    leaf = name.split("__")[-1].split(".")[-1]
    return f"Araç kullanıyor: {_short(leaf, 28)}" if leaf else "Araç kullanıyor"


def _codex(event):
    kind = event.get("type")
    if kind in {"turn.started", "thread.started"}:
        return "Düşünüyor…"
    if kind not in {"item.started", "item.updated", "item.completed"}:
        return None
    item = event.get("item") or {}
    item_type = item.get("type")
    started = kind != "item.completed"
    if item_type == "reasoning":
        return "Düşünüyor…"
    if item_type == "command_execution":
        return ("Komut çalıştırıyor: " if started else "Komut bitti: ") + _short(item.get("command"))
    if item_type == "file_change":
        changes = item.get("changes") or []
        first = changes[0].get("path") if changes and isinstance(changes[0], dict) else ""
        return "Dosya düzenliyor" + (f": {_leaf(first)}" if first else "")
    if item_type == "mcp_tool_call":
        return _tool_label(item.get("tool"))
    if item_type == "web_search":
        return "Web'de arıyor" + (f": {_short(item.get('query'), 32)}" if item.get("query") else "")
    if item_type == "todo_list":
        return "Plan çıkarıyor"
    if item_type in {"image_generation", "image_generation_call", "image_generation_end"}:
        return "Görsel üretiyor"
    if item_type in {"view_image", "view_image_tool_call", "image_view"}:
        return "Görsele bakıyor" + (f": {_leaf(item.get('path'))}" if item.get("path") else "")
    if item_type in {"collab_tool_call", "sub_agent", "agent_spawn"}:
        return "Yardımcı ajan çalıştırıyor"
    if item_type == "agent_message":
        return "Yanıt yazıyor…"
    return None


def _antigravity(event):
    if event.get("event") == "init":
        return "Düşünüyor…"
    if event.get("event") != "step_update":
        return None
    step = event.get("step_update") or {}
    tool = step.get("tool_name")
    if tool:
        params = (step.get("tool_info") or {}).get("parameters") or {}
        return _with_detail(_tool_label(tool), params)
    if step.get("text_delta"):
        return "Yanıt yazıyor…"
    if step.get("thinking") or step.get("thought"):
        return "Düşünüyor…"
    return None


def _claude(event):
    kind = event.get("type")
    if kind == "system" and event.get("subtype") == "init":
        return "Düşünüyor…"
    if kind != "assistant":
        return None
    blocks = [b for b in (event.get("message") or {}).get("content") or [] if isinstance(b, dict)]
    for block in reversed(blocks):
        if block.get("type") == "tool_use":
            name = str(block.get("name") or "")
            label = CLAUDE_TOOLS.get(name) or _tool_label(name)
            return _with_detail(label, block.get("input") or {})
        if block.get("type") in {"thinking", "redacted_thinking"}:
            return "Düşünüyor…"
        if block.get("type") == "text" and block.get("text"):
            return "Yanıt yazıyor…"
    return None


def describe_activity(provider, run):
    """Latest human-readable activity for a run record, or None."""
    reader = {"codex": _codex, "antigravity": _antigravity, "claude": _claude}.get(provider)
    if reader is None or not isinstance(run, dict):
        return None
    for event in reversed(run.get("events") or []):
        if isinstance(event, dict):
            text = reader(event)
            if text:
                return text
    return None


# 14 Dec (Ali): "ajanlar çok uzun yazıyor ve karışık görünüyor". The chat shows what an agent
# did as a step card in plain words a non-programmer reads: present tense while the step runs,
# past tense once it is done ("hesap.py dosyasını yazdı"). Commands are never shown; only what
# they are for. Thinking and writing the reply are not steps. Display only, like the line above.
_PLAIN_FIXED = {
    "Plan çıkarıyor": ("Plan çıkarıyor", "Planı çıkardı"),
    "Görsel üretiyor": ("Görsel üretiyor", "Görsel üretti"),
    "Görsele bakıyor": ("Görsele bakıyor", "Görsele baktı"),
    "Yardımcı ajan çalıştırıyor": ("Yardımcı ajan çalıştırıyor", "Yardımcı ajan çalıştırdı"),
    "Dosya arıyor": ("Projede arıyor", "Projede aradı"),
    "Kodda arıyor": ("Projede arıyor", "Projede aradı"),
    "Pencere erişimi istiyor": ("Pencere erişimi istiyor", "Pencere erişimi istedi"),
    "Pencereyi öne alıyor": ("Pencereyi öne alıyor", "Pencereyi öne aldı"),
    "Ekranı inceliyor": ("Ekranı inceliyor", "Ekranı inceledi"),
    "Pencerede işlem yapıyor": ("Pencerede işlem yapıyor", "Pencerede işlem yaptı"),
    "Sonucu doğruluyor": ("Sonucu doğruluyor", "Sonucu doğruladı"),
    "Açık pencerelere bakıyor": ("Açık pencerelere bakıyor", "Açık pencerelere baktı"),
    "Uygulama açıyor": ("Uygulama açıyor", "Uygulama açtı"),
    "Klavyeyle yazıyor": ("Klavyeyle yazıyor", "Klavyeyle yazdı"),
    "Web/medya işlemi yapıyor": ("Web/medya işlemi yapıyor", "Web/medya işlemi yaptı"),
    "Sistem bilgisine bakıyor": ("Sistem bilgisine bakıyor", "Sistem bilgisine baktı"),
    "Görev durumunu okuyor": ("Görev durumuna bakıyor", "Görev durumuna baktı"),
    "Ekip arkadaşını bekliyor": ("Ekip arkadaşını bekliyor", "Ekip arkadaşını bekledi"),
    "Ekibe not yazıyor": ("Ekibe not yazıyor", "Ekibe not yazdı"),
    "Günlüğü okuyor": ("Günlüğü okuyor", "Günlüğü okudu"),
    "Arka planı izliyor": ("Arka planı izliyor", "Arka planı izledi"),
}
_PLAIN_FILE = {
    "Dosya okuyor": ("dosyasını okuyor", "dosyasını okudu", "Dosya okuyor", "Dosya okudu"),
    "Dosya yazıyor": ("dosyasını yazıyor", "dosyasını yazdı", "Dosya yazıyor", "Dosya yazdı"),
    "Dosya düzenliyor": ("dosyasını düzenliyor", "dosyasını düzenledi", "Dosya düzenliyor", "Dosya düzenledi"),
    "Klasörü inceliyor": ("klasörüne bakıyor", "klasörüne baktı", "Klasöre bakıyor", "Klasöre baktı"),
    "Web sayfası okuyor": ("sayfasını okuyor", "sayfasını okudu", "Web sayfası okuyor", "Web sayfası okudu"),
}
_TEST_COMMAND = re.compile(r"\b(pytest|unittest|run_safe_tests|jest|vitest|mocha|(npm|pnpm|yarn)\s+(run\s+)?test|"
                           r"(go|cargo|dotnet)\s+test|tests?[\\/.]|test_\w+)", re.I)
_INSTALL_COMMAND = re.compile(r"\b(pip3?\s+install|npm\s+(i|install|ci)\b|yarn\s+add|pnpm\s+(add|install)|winget|choco)", re.I)
_RUN_COMMAND = re.compile(r"\b(python3?|py|node|deno|java|\.exe)\b", re.I)


def plain_step(text):
    """{"now", "done"} in everyday Turkish for one activity line, or None when it is not a step."""
    text = str(text or "").strip()
    if not text or text.startswith(("Düşünüyor", "Yanıt yazıyor", "Komut bitti")):
        return None
    label, _, detail = text.partition(":")
    label, detail = label.strip(), detail.strip()
    if label in _PLAIN_FIXED:
        now, done = _PLAIN_FIXED[label]
    elif label in _PLAIN_FILE:
        now_tail, done_tail, now_bare, done_bare = _PLAIN_FILE[label]
        name = _short(detail, 36)
        now, done = (f"{name} {now_tail}", f"{name} {done_tail}") if name else (now_bare, done_bare)
    elif label == "Web'de arıyor":
        query = _short(detail, 36)
        now, done = (f"Web'de arıyor: {query}", f"Web'de aradı: {query}") if query else ("Web'de arıyor", "Web'de aradı")
    elif label == "Komut çalıştırıyor":
        if _is_game_command(detail):
            now, done = "Oyunu deniyor", "Oyunu denedi"
        elif _TEST_COMMAND.search(detail):
            now, done = "Testleri çalıştırıyor", "Testleri çalıştırdı"
        elif _INSTALL_COMMAND.search(detail):
            now, done = "Gerekli paketleri kuruyor", "Gerekli paketleri kurdu"
        elif re.match(r"\s*git\b", detail, re.I):
            now, done = "Değişiklik kaydına bakıyor", "Değişiklik kaydına baktı"
        elif _RUN_COMMAND.search(detail):
            now, done = "Programı çalıştırıyor", "Programı çalıştırdı"
        else:
            now, done = "Bir komut çalıştırıyor", "Bir komut çalıştırdı"
    else:
        now, done = "Bir araç kullanıyor", "Bir araç kullandı"
    return {"now": now, "done": done}
