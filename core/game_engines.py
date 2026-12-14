"""Which game engine a project uses, and how SpeS checks and opens it (14 Dec 2026).

User request (14 Dec): SpeS must build games with every engine, not only pygame. This module
is the one place that knows engines. It reads only the project's own marker files and returns:

- ``detect(project)``: the engine (or None and why). Ambiguous projects are never guessed.
- ``check_argv(project)``: a headless command that loads/compiles the project and runs its own
  tests where the engine has a standard runner. Chosen by SpeS from this fixed table, never
  by an agent, exactly like ``core.job_intent.detected_check``.
- ``launch_argv(project)``: the command that opens the game in a window, for
  ``core.launch_check.observe`` (look only, no input).
- ``writer_rule(project)``: a short Turkish note for the writer's prompt (engine, how SpeS
  checks it, where to keep tests).

Engine executables come from ``SPES_<ENGINE>_PATH`` or PATH (and a few standard install folders
on Windows). A missing engine is "not tried" with its reason, never a code defect. Nothing here
starts a process.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

_SKIP_DIRS = {".git", "node_modules", "Library", "Temp", "Intermediate", "Binaries", "Saved", "DerivedDataCache",
              ".godot", ".import", "target", "bin", "obj", "dist", "build", ".venv", "venv", "__pycache__"}


@dataclass(frozen=True)
class Engine:
    key: str
    name: str
    language: str
    executables: tuple = ()
    env: str = ""
    notes: str = ""
    windows_dirs: tuple = field(default=())


ENGINES = {
    "godot": Engine("godot", "Godot", "GDScript / C#",
                    ("godot", "godot4", "godot.exe", "Godot_v4-stable_win64_console.exe", "Godot_v4-stable_win64.exe"),
                    "SPES_GODOT_PATH", "Test için GUT (addons/gut) ya da GdUnit4 (addons/gdUnit4) kullan."),
    "unity": Engine("unity", "Unity", "C#", ("Unity", "Unity.exe", "unity-editor"), "SPES_UNITY_PATH",
                    "Testler Assets/Tests altında Unity Test Framework (EditMode) testleri olsun.",
                    ("C:/Program Files/Unity/Hub/Editor",)),
    "unreal": Engine("unreal", "Unreal Engine", "C++ / Blueprint", ("UnrealEditor-Cmd", "UnrealEditor-Cmd.exe"),
                     "SPES_UNREAL_PATH", "Otomasyon testleri Project filtresiyle çalışır.",
                     ("C:/Program Files/Epic Games",)),
    "pygame": Engine("pygame", "pygame", "Python", ("python",), "",
                     "SpeS oyunu açar ve spes_deneme.json ile dener."),
    "python-gui": Engine("python-gui", "Python (arcade / pyglet)", "Python", ("python",), ""),
    "love2d": Engine("love2d", "LÖVE", "Lua", ("love", "love.exe", "lovec.exe"), "SPES_LOVE_PATH",
                     "", ("C:/Program Files/LOVE",)),
    "defold": Engine("defold", "Defold", "Lua", (), "",
                     "Komut satırı derlemesi bob.jar ister (SPES_DEFOLD_BOB)."),
    "bevy": Engine("bevy", "Bevy", "Rust", ("cargo", "cargo.exe"), "SPES_CARGO_PATH"),
    "ebitengine": Engine("ebitengine", "Ebitengine", "Go", ("go", "go.exe"), "SPES_GO_PATH"),
    "monogame": Engine("monogame", "MonoGame", "C#", ("dotnet", "dotnet.exe"), "SPES_DOTNET_PATH"),
    "phaser": Engine("phaser", "Phaser", "JavaScript", ("npm.cmd", "npm"), "", "SpeS sayfayı denetler."),
    "pixijs": Engine("pixijs", "PixiJS", "JavaScript", ("npm.cmd", "npm"), "", "SpeS sayfayı denetler."),
    "threejs": Engine("threejs", "three.js", "JavaScript", ("npm.cmd", "npm"), "", "SpeS sayfayı denetler."),
    "babylon": Engine("babylon", "Babylon.js", "JavaScript", ("npm.cmd", "npm"), "", "SpeS sayfayı denetler."),
    "gamemaker": Engine("gamemaker", "GameMaker", "GML", (), "",
                        "GameMaker'ın komut satırı derlemesi yok; SpeS yalnız dosyaları okur."),
    "roblox": Engine("roblox", "Roblox (Rojo)", "Luau", ("rojo", "rojo.exe"), "SPES_ROJO_PATH",
                     "Roblox Studio'yu SpeS açmaz; rojo build ile yerleri derler."),
}

_WEB_LIBS = (("phaser", "phaser"), ("pixijs", "pixi.js"), ("threejs", "three"), ("babylon", "@babylonjs/core"),
             ("babylon", "babylonjs"))
_WEB_SCRIPT = (("phaser", re.compile(r"phaser(?:\.min)?\.js", re.I)), ("pixijs", re.compile(r"pixi(?:\.min)?\.js", re.I)),
               ("threejs", re.compile(r"three(?:\.module)?(?:\.min)?\.js", re.I)),
               ("babylon", re.compile(r"babylon(?:\.max)?\.js", re.I)))


_WEB_KEYS = frozenset({"phaser", "pixijs", "threejs", "babylon"})


def _read(path: Path, limit: int = 200_000) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit)
    except OSError:
        return ""


def _shallow(root: Path, pattern: str, depth: int = 2) -> list[Path]:
    """Files matching ``pattern`` in the root and up to ``depth`` folders below, skipping build dirs."""
    found, frontier = [], [root]
    for level in range(depth + 1):
        nxt = []
        for folder in frontier:
            try:
                entries = list(folder.iterdir())
            except OSError:
                continue
            for entry in entries:
                if entry.is_symlink():
                    continue
                if entry.is_file() and entry.match(pattern):
                    found.append(entry)
                elif entry.is_dir() and entry.name not in _SKIP_DIRS and level < depth:
                    nxt.append(entry)
        frontier = nxt
    return sorted(found)


def _package_deps(root: Path) -> set:
    try:
        data = json.loads(_read(root / "package.json"))
    except ValueError:
        return set()
    deps = set()
    for key in ("dependencies", "devDependencies"):
        if isinstance(data.get(key), dict):
            deps.update(str(name) for name in data[key])
    return deps


def _python_engine(root: Path) -> tuple[str | None, str]:
    from core.launch_check import detected_entry, gui_modules
    entry, why = detected_entry(root)
    if entry is None:
        return None, why
    modules = gui_modules(entry)
    if "pygame" in modules:
        return "pygame", ""
    if modules & {"arcade", "pyglet"}:
        return "python-gui", ""
    return None, "oyun motoru değil, sıradan bir Python penceresi"


def candidates(project) -> list[str]:
    """Every engine whose markers the project has (several means ambiguous)."""
    root = Path(str(project or ""))
    if not root.is_dir():
        return []
    found = []
    if (root / "project.godot").is_file():
        found.append("godot")
    if (root / "ProjectSettings" / "ProjectVersion.txt").is_file() and (root / "Assets").is_dir():
        found.append("unity")
    if list(root.glob("*.uproject")):
        found.append("unreal")
    if (root / "game.project").is_file():
        found.append("defold")
    if list(root.glob("*.yyp")):
        found.append("gamemaker")
    if (root / "default.project.json").is_file():
        found.append("roblox")
    cargo = _read(root / "Cargo.toml")
    if re.search(r"^\s*bevy\s*=", cargo, re.M) or re.search(r"^\s*\[dependencies\.bevy\]", cargo, re.M):
        found.append("bevy")
    if "github.com/hajimehoshi/ebiten" in _read(root / "go.mod"):
        found.append("ebitengine")
    if any("monogame" in _read(p).lower() for p in _shallow(root, "*.csproj", 1)) and "unity" not in found:
        found.append("monogame")
    main_lua = _read(root / "main.lua")
    if main_lua and re.search(r"\blove\.(?:load|draw|update)\b", main_lua) and "defold" not in found:
        found.append("love2d")
    deps = _package_deps(root)
    web = [key for key, dep in _WEB_LIBS if dep in deps]
    if not web:
        page = _read(root / "index.html")
        web = [key for key, rx in _WEB_SCRIPT if rx.search(page)]
    for key in web:
        if key not in found:
            found.append(key)
    if not found:
        key, _ = _python_engine(root)
        if key:
            found.append(key)
    return found


def detect(project) -> tuple[str | None, str]:
    """(engine key, "") or (None, why). A project with two engines' markers is ambiguous."""
    root = Path(str(project or ""))
    if not root.is_dir():
        return None, "proje klasörü yok"
    found = candidates(root)
    # A web front end inside an engine project (Godot web export, docs) does not make it ambiguous.
    engines = [k for k in found if k not in _WEB_KEYS] or found
    if len(engines) == 1:
        return engines[0], ""
    if len(engines) > 1:
        return None, "birden çok motor işareti: " + ", ".join(ENGINES[k].name for k in engines)
    return None, "oyun motoru bulunamadı"


def executable(key: str) -> str | None:
    """The engine's program: SPES_<ENGINE>_PATH first, then PATH, then standard install folders."""
    engine = ENGINES.get(key)
    if engine is None:
        return None
    if engine.env:
        value = os.getenv(engine.env, "").strip().strip('"')
        if value and Path(value).is_file():
            return value
    for name in engine.executables:
        found = shutil.which(name)
        if found:
            return found
    for base in engine.windows_dirs:
        folder = Path(base)
        if not folder.is_dir():
            continue
        names = {n.lower() for n in engine.executables}
        hits = sorted((p for p in folder.rglob("*.exe") if p.name.lower() in names), reverse=True)
        if hits:
            return str(hits[0])
    return None


def _godot_tests(root: Path) -> list[str]:
    if (root / "addons" / "gut" / "gut_cmdln.gd").is_file():
        return ["-s", "res://addons/gut/gut_cmdln.gd", "-gdir=res://test", "-ginclude_subdirs", "-gexit"]
    if (root / "addons" / "gdUnit4" / "bin" / "GdUnitCmdTool.gd").is_file():
        return ["-s", "res://addons/gdUnit4/bin/GdUnitCmdTool.gd", "-a", "res://test", "--ignoreHeadlessMode"]
    return []


def check_argv(project, *, results_dir=None) -> tuple[list[str] | None, str]:
    """(argv, "") for the engine's headless check, or (None, why). ``results_dir`` receives logs
    and test result files when the engine writes them to a path (Unity, Unreal)."""
    root = Path(str(project or ""))
    key, why = detect(root)
    if key is None:
        return None, why
    if key in {"pygame", "python-gui"}:
        return None, "Python oyunu: SpeS kendi Python denetimini kullanır"
    if key in _WEB_KEYS:
        return None, "web oyunu: SpeS sayfayı web denetimiyle açar"
    if key == "gamemaker":
        return None, ENGINES[key].notes
    if key == "defold":
        bob = os.getenv("SPES_DEFOLD_BOB", "").strip().strip('"')
        java = shutil.which("java") or shutil.which("java.exe")
        if not (bob.lower().endswith(".jar") and Path(bob).is_file()):
            return None, "Defold için SPES_DEFOLD_BOB bob.jar dosyasını göstermeli"
        if not java:
            return None, "Defold derlemesi için Java bulunamadı"
        return [java, "-jar", bob, "--root", str(root), "build"], ""
    exe = executable(key)
    if not exe:
        engine = ENGINES[key]
        hint = f" ({engine.env} ile yolunu verebilirsin)" if engine.env else ""
        return None, f"{engine.name} bu bilgisayarda bulunamadı{hint}"
    out = Path(str(results_dir)) if results_dir else root
    if key == "godot":
        tests = _godot_tests(root)
        if tests:
            return [exe, "--headless", "--path", str(root), *tests], ""
        return [exe, "--headless", "--path", str(root), "--import"], ""
    if key == "unity":
        argv = [exe, "-batchmode", "-nographics", "-projectPath", str(root), "-logFile", str(out / "unity.log")]
        if _shallow(root / "Assets", "*.asmdef", 4) and (root / "Assets").is_dir() and any(
                "Tests" in p.parts or "Test" in p.stem for p in _shallow(root / "Assets", "*.asmdef", 4)):
            return argv + ["-runTests", "-testPlatform", "EditMode",
                           "-testResults", str(out / "unity-tests.xml")], ""
        return argv + ["-quit"], ""
    if key == "unreal":
        project_file = sorted(root.glob("*.uproject"))[0]
        return [exe, str(project_file), "-ExecCmds=Automation RunTests Project; Quit", "-unattended",
                "-nullrhi", "-nopause", "-nosplash", "-NoSound", "-log", f"-ABSLOG={out / 'unreal.log'}"], ""
    if key == "love2d":
        luac = shutil.which("luac") or shutil.which("luac5.1") or shutil.which("luac.exe")
        if luac:
            files = [str(p) for p in _shallow(root, "*.lua", 3)][:400]
            return [luac, "-p", *files], ""
        return None, "LÖVE'nin başsız denetimi yok ve luac bulunamadı; SpeS oyunu açarak bakar"
    if key == "bevy":
        return [exe, "test", "--quiet"], ""
    if key == "ebitengine":
        return [exe, "test", "./..."], ""
    if key == "monogame":
        tests = [p for p in _shallow(root, "*.csproj", 2) if "test" in p.stem.lower()]
        return [exe, "test" if tests else "build", "--nologo"], ""
    if key == "roblox":
        return [exe, "build", "-o", str(out / "build.rbxlx")], ""
    return None, "bu motor için denetim tanımlı değil"


def launch_argv(project) -> tuple[list[str] | None, str]:
    """(argv, "") that opens the game in a window for SpeS's look, or (None, why).

    Python and web games keep their own paths (launch_check, web_check). Editors that cannot
    open a game without a full build (Unity, Unreal, GameMaker, Roblox) are not opened."""
    root = Path(str(project or ""))
    key, why = detect(root)
    if key is None:
        return None, why
    if key in {"pygame", "python-gui"} | _WEB_KEYS:
        return None, "kendi yolu var"
    if key in {"unity", "unreal", "gamemaker", "roblox", "defold"}:
        return None, f"{ENGINES[key].name} oyunu SpeS derlenmiş paket olmadan açmaz"
    exe = executable(key)
    if not exe:
        return None, f"{ENGINES[key].name} bu bilgisayarda bulunamadı"
    if key == "godot":
        return [exe, "--path", str(root)], ""
    if key == "love2d":
        return [exe, str(root)], ""
    if key == "bevy":
        return [exe, "run", "--quiet"], ""
    if key == "ebitengine":
        return [exe, "run", "."], ""
    if key == "monogame":
        return [exe, "run"], ""
    return None, "bu motor için açma tanımlı değil"


def writer_rule(project) -> str:
    """A short note for the writer: the engine SpeS sees and how SpeS will check the game."""
    root = Path(str(project or ""))
    key, why = detect(root)
    if key is None:
        if why.startswith("birden çok motor"):
            return f"OYUN MOTORU: {why}. Tek motorla devam et; diğerinin dosyalarını ekleme."
        return ("OYUN MOTORU: henüz seçilmedi. Hedefe uygun bir motor seç (ör. Godot, pygame, Phaser, LÖVE) ve "
                "projenin kökünde o motorun standart proje dosyasını oluştur (project.godot, main.py, "
                "package.json/index.html, main.lua ...). SpeS motoru bu dosyadan tanır.")
    engine = ENGINES[key]
    argv, check_why = check_argv(root)
    check = ("SpeS her taştan sonra şunu çalıştırır: " + " ".join(Path(argv[0]).name if i == 0 else a
                                                                 for i, a in enumerate(argv[:8]))
             if argv else f"SpeS'in başsız denetimi: {check_why}")
    parts = [f"OYUN MOTORU: {engine.name} ({engine.language}). {check}."]
    if engine.notes:
        parts.append(engine.notes)
    if key not in _WEB_KEYS:
        parts.append("Oyunun anlık durumunu (puan, can, sahne) proje kökünde spes_durum.json dosyasına küçük "
                     "bir JSON nesnesi olarak yaz; SpeS denerken bu dosyayı okur.")
    return " ".join(parts)
