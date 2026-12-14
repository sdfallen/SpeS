"""Every engine, not only pygame (core.game_engines, 14 Dec 2026).

Nothing here starts an engine: executables are faked with files and env vars, and only the
argv SpeS would run is checked."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import game_engines as ge


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "oyun"
        self.root.mkdir()
        self.bin = Path(self.tmp.name) / "bin"
        self.bin.mkdir()

    def put(self, rel, text=""):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def fake_exe(self, name):
        path = self.bin / name
        path.write_text("", encoding="utf-8")
        return str(path)


class DetectTests(Base):
    def test_each_engine_is_found_from_its_own_marker(self):
        cases = {
            "godot": {"project.godot": "[application]"},
            "unity": {"ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 6000.0", "Assets/.keep": ""},
            "unreal": {"Shooter.uproject": "{}"},
            "defold": {"game.project": "[project]"},
            "gamemaker": {"Platformer.yyp": "{}"},
            "roblox": {"default.project.json": "{}"},
            "bevy": {"Cargo.toml": "[dependencies]\nbevy = \"0.15\"\n"},
            "ebitengine": {"go.mod": "module x\nrequire github.com/hajimehoshi/ebiten/v2 v2.8.0\n"},
            "monogame": {"Game.csproj": "<PackageReference Include=\"MonoGame.Framework.DesktopGL\" />"},
            "love2d": {"main.lua": "function love.draw() end"},
            "phaser": {"package.json": "{\"dependencies\": {\"phaser\": \"^3.80.0\"}}"},
            "threejs": {"index.html": "<script src=\"three.module.min.js\"></script>"},
            "pygame": {"main.py": "import pygame\npygame.init()\n"},
        }
        for key, files in cases.items():
            with self.subTest(key=key):
                for child in list(self.root.iterdir()):
                    if child.is_dir():
                        import shutil
                        shutil.rmtree(child)
                    else:
                        child.unlink()
                for rel, text in files.items():
                    self.put(rel, text)
                self.assertEqual(ge.detect(self.root), (key, ""))

    def test_two_engines_are_ambiguous_never_guessed(self):
        self.put("project.godot")
        self.put("Shooter.uproject", "{}")
        key, why = ge.detect(self.root)
        self.assertIsNone(key)
        self.assertIn("birden çok motor", why)

    def test_a_web_page_inside_an_engine_project_is_not_ambiguous(self):
        self.put("project.godot")
        self.put("docs/index.html", "")
        self.put("package.json", "{\"devDependencies\": {\"three\": \"1\"}}")
        self.assertEqual(ge.detect(self.root), ("godot", ""))

    def test_an_empty_or_missing_folder_has_no_engine(self):
        self.assertIsNone(ge.detect(self.root)[0])
        self.assertEqual(ge.detect(self.root / "yok"), (None, "proje klasörü yok"))

    def test_build_folders_are_not_searched(self):
        self.put("node_modules/x/Game.csproj", "MonoGame")
        self.assertIsNone(ge.detect(self.root)[0])


class CheckTests(Base):
    def env(self, **values):
        patcher = patch.dict(os.environ, values)
        patcher.start()
        self.addCleanup(patcher.stop)

    def no_path(self):
        patcher = patch.object(ge.shutil, "which", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_godot_runs_gut_when_present_else_imports_headless(self):
        self.no_path()
        exe = self.fake_exe("godot.exe")
        self.env(SPES_GODOT_PATH=exe)
        self.put("project.godot")
        argv, why = ge.check_argv(self.root)
        self.assertEqual(argv, [exe, "--headless", "--path", str(self.root), "--import"], why)
        self.put("addons/gut/gut_cmdln.gd")
        argv, _ = ge.check_argv(self.root)
        self.assertIn("res://addons/gut/gut_cmdln.gd", argv)
        self.assertIn("-gexit", argv)

    def test_unity_runs_edit_mode_tests_only_when_a_test_assembly_exists(self):
        self.no_path()
        exe = self.fake_exe("Unity.exe")
        self.env(SPES_UNITY_PATH=exe)
        self.put("ProjectSettings/ProjectVersion.txt")
        self.put("Assets/Scripts/Player.cs")
        results = Path(self.tmp.name) / "out"
        argv, _ = ge.check_argv(self.root, results_dir=results)
        self.assertEqual(argv[:5], [exe, "-batchmode", "-nographics", "-projectPath", str(self.root)])
        self.assertEqual(argv[-1], "-quit")
        self.put("Assets/Tests/EditMode/Tests.asmdef", "{}")
        argv, _ = ge.check_argv(self.root, results_dir=results)
        self.assertIn("-runTests", argv)
        self.assertNotIn("-quit", argv)
        self.assertIn(str(results / "unity-tests.xml"), argv)

    def test_unreal_runs_project_automation_without_a_renderer(self):
        self.no_path()
        exe = self.fake_exe("UnrealEditor-Cmd.exe")
        self.env(SPES_UNREAL_PATH=exe)
        project = self.put("Shooter.uproject", "{}")
        argv, _ = ge.check_argv(self.root)
        self.assertEqual(argv[:2], [exe, str(project)])
        self.assertIn("-ExecCmds=Automation RunTests Project; Quit", argv)
        self.assertIn("-nullrhi", argv)
        self.assertIn("-unattended", argv)

    def test_a_missing_engine_is_not_tried_with_its_reason(self):
        self.no_path()
        self.env(SPES_GODOT_PATH="")
        self.put("project.godot")
        argv, why = ge.check_argv(self.root)
        self.assertIsNone(argv)
        self.assertIn("Godot bu bilgisayarda bulunamadı", why)
        self.assertIn("SPES_GODOT_PATH", why)

    def test_python_web_and_gamemaker_keep_their_own_paths(self):
        self.put("main.py", "import pygame\n")
        self.assertIsNone(ge.check_argv(self.root)[0])
        self.assertIsNone(ge.launch_argv(self.root)[0])
        (self.root / "main.py").unlink()
        self.put("Game.yyp", "{}")
        self.assertIsNone(ge.check_argv(self.root)[0])

    def test_defold_needs_bob_jar_and_java(self):
        self.put("game.project")
        self.env(SPES_DEFOLD_BOB="")
        self.assertIn("SPES_DEFOLD_BOB", ge.check_argv(self.root)[1])
        bob = self.fake_exe("bob.jar")
        self.env(SPES_DEFOLD_BOB=bob)
        with patch.object(ge.shutil, "which", side_effect=lambda n: "/usr/bin/java" if n == "java" else None):
            argv, _ = ge.check_argv(self.root)
        self.assertEqual(argv, ["/usr/bin/java", "-jar", bob, "--root", str(self.root), "build"])

    def test_cargo_go_and_dotnet_engines_use_their_test_runners(self):
        self.no_path()
        cargo = self.fake_exe("cargo")
        self.env(SPES_CARGO_PATH=cargo)
        self.put("Cargo.toml", "[dependencies]\nbevy = \"0.15\"\n")
        self.assertEqual(ge.check_argv(self.root)[0], [cargo, "test", "--quiet"])
        self.assertEqual(ge.launch_argv(self.root)[0], [cargo, "run", "--quiet"])

    def test_editors_that_need_a_build_are_never_opened(self):
        self.no_path()
        exe = self.fake_exe("Unity.exe")
        self.env(SPES_UNITY_PATH=exe)
        self.put("ProjectSettings/ProjectVersion.txt")
        self.put("Assets/.keep")
        argv, why = ge.launch_argv(self.root)
        self.assertIsNone(argv)
        self.assertIn("açmaz", why)


class WriterRuleTests(Base):
    def test_an_engine_project_names_the_engine_and_the_state_file(self):
        with patch.object(ge.shutil, "which", return_value=None):
            self.put("project.godot")
            rule = ge.writer_rule(self.root)
        self.assertIn("OYUN MOTORU: Godot", rule)
        self.assertIn("spes_durum.json", rule)

    def test_a_web_game_gets_no_state_file_note(self):
        self.put("package.json", "{\"dependencies\": {\"phaser\": \"3\"}}")
        self.assertNotIn("spes_durum.json", ge.writer_rule(self.root))

    def test_an_empty_project_is_asked_to_pick_one_engine(self):
        self.assertIn("henüz seçilmedi", ge.writer_rule(self.root))


class JobIntentTests(Base):
    def test_detected_check_uses_the_engine_table(self):
        from core import job_intent
        with patch.object(ge.shutil, "which", return_value=None):
            exe = self.fake_exe("godot.exe")
            with patch.dict(os.environ, {"SPES_GODOT_PATH": exe}):
                self.put("project.godot")
                argv = job_intent.detected_check(str(self.root))
        self.assertEqual(argv[:3], [exe, "--headless", "--path"])


if __name__ == "__main__":
    unittest.main()
