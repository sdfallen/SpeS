"""Sohbet model choice and Eos's default model (11 Dec 2026).

The downloaded 0.1.0 build started every new chat on Gemini 3.8 Flash while
Eos's own default was Gemini 4 Argon, and Sohbet hid every model picker.
"""
import io
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core.agent_chat import AgentChatService as AgentChat
from core.antigravity_runtime import AntigravityRuntime
from core.conversation_store import ConversationStore
from core.model_defaults import ANTIGRAVITY_DEFAULT_MODEL

ROOT = Path(__file__).resolve().parents[1]


class FakeProcess:
    pid = 4242

    def __init__(self):
        self.stdout = io.StringIO('{"event":"result","result":{"status":"SUCCESS","response":"ok"}}\n')
        self.stderr = io.StringIO("")

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0

    def terminate(self):
        pass

    def kill(self):
        pass


class DefaultModelTests(unittest.TestCase):
    def test_new_chat_starts_on_the_runtime_default(self):
        self.assertEqual(ConversationStore.DEFAULT_MODELS["antigravity"]["model"], AntigravityRuntime.DEFAULT_MODEL)
        self.assertEqual(AntigravityRuntime.DEFAULT_MODEL, ANTIGRAVITY_DEFAULT_MODEL)
        with tempfile.TemporaryDirectory() as tmp:
            store = ConversationStore(Path(tmp) / "conversations.json")
            conv = store.create("Yeni Sohbet", "collaboration")
            self.assertEqual(store.get_agent_model(conv["id"], "antigravity")["model"], ANTIGRAVITY_DEFAULT_MODEL)


class UnofferedModelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        exe = self.root / "agy.exe"
        exe.touch()
        self.runtime = AntigravityRuntime(exe)
        self.runtime._models_cache = {
            "default_model": ANTIGRAVITY_DEFAULT_MODEL,
            "models": [{"id": ANTIGRAVITY_DEFAULT_MODEL}, {"id": "gemini-4-argon-low"}]}

    def tearDown(self):
        self.runtime.shutdown()
        self.tmp.cleanup()

    def start(self, model, effort):
        with patch("core.antigravity_runtime.subprocess.Popen", return_value=FakeProcess()) as popen:
            run = self.runtime.start("merhaba", self.root, model=model, effort=effort)
        return run, popen.call_args.args[0]

    def test_a_model_the_cli_no_longer_offers_runs_on_its_default(self):
        run, command = self.start("gemini-3.8-flash-low", "low")
        self.assertEqual(command[command.index("--model") + 1], ANTIGRAVITY_DEFAULT_MODEL)
        self.assertNotIn("--effort", command)  # the default model fixes its own effort
        self.assertEqual(run["model"], ANTIGRAVITY_DEFAULT_MODEL)
        self.assertEqual(run["model_replaced"], "gemini-3.8-flash-low")

    def test_an_offered_model_is_kept(self):
        run, command = self.start("gemini-4-argon-low", "low")
        self.assertEqual(command[command.index("--model") + 1], "gemini-4-argon-low")
        self.assertIsNone(run["model_replaced"])

    def test_without_a_model_list_nothing_is_changed(self):
        self.runtime._models_cache = None
        run, command = self.start("gemini-3.8-flash-low", "low")
        self.assertEqual(command[command.index("--model") + 1], "gemini-3.8-flash-low")
        self.assertIsNone(run["model_replaced"])

    def test_the_chat_keeps_the_model_that_ran(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ConversationStore(Path(tmp) / "conversations.json")
            conv = store.create("Yeni Sohbet", "antigravity")
            store.update_agent_model(conv["id"], "antigravity", model="gemini-3.8-flash-low", effort="low")
            meta = {}
            AgentChat._keep_replaced_model(SimpleNamespace(store=store), conv["id"], "antigravity",
                                           {"model": ANTIGRAVITY_DEFAULT_MODEL, "effort": None,
                                            "model_replaced": "gemini-3.8-flash-low"}, meta)
            self.assertEqual(store.get_agent_model(conv["id"], "antigravity")["model"], ANTIGRAVITY_DEFAULT_MODEL)
            self.assertEqual(meta["model_replaced"], "gemini-3.8-flash-low")


class HydrogenDefaultTests(unittest.TestCase):
    """Ali, 11 Dec 2026: Argon uses too much quota, Eos defaults to Gemini 4 Hydrogen."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        exe = Path(self.tmp.name) / "agy.exe"
        exe.touch()
        self.runtime = AntigravityRuntime(exe)

    def tearDown(self):
        self.runtime.shutdown()
        self.tmp.cleanup()

    def test_eos_defaults_to_gemini_4_hydrogen(self):
        self.assertTrue(ANTIGRAVITY_DEFAULT_MODEL.startswith("gemini-4-hydrogen"))

    def test_a_listed_default_is_used_as_is(self):
        ids = ["gemini-3.8-flash-low", ANTIGRAVITY_DEFAULT_MODEL]
        self.assertEqual(self.runtime._listed_default(ids), ANTIGRAVITY_DEFAULT_MODEL)

    def test_hydrogen_under_another_id_is_preferred_over_other_models(self):
        ids = ["gemini-4-argon-medium", "gemini-4-hydrogen-preview-low", "gemini-4-hydrogen-preview-medium"]
        self.assertEqual(self.runtime._listed_default(ids), "gemini-4-hydrogen-preview-medium")

    def test_without_hydrogen_the_first_listed_model_is_used(self):
        self.assertEqual(self.runtime._listed_default(["gemini-4-argon-medium"]), "gemini-4-argon-medium")


class SohbetPickerTests(unittest.TestCase):
    def test_sohbet_composer_mirrors_every_agent_picker(self):
        from ui.shell import SHELL_MARKUP
        row = re.search(r'<div class="chat-models space-chat-only" id="chatModelRow".*?</div>', SHELL_MARKUP, re.S)
        self.assertIsNotNone(row)
        mirrors = re.findall(r'data-mirror="(\w+)"', row.group(0))
        self.assertEqual(mirrors, ["agyModelSelect", "codexModelSelect", "claudeModelSelect"])
        for target in mirrors:
            self.assertIn(f'id="{target}"', SHELL_MARKUP)

    def test_sohbet_does_not_hide_the_composer_pickers(self):
        css = (ROOT / "assets/workspace.css").read_text(encoding="utf-8")
        hidden = re.search(r':root\[data-space="chat"\] \.lane-col,.*?\{ display: none !important; \}', css, re.S).group(0)
        self.assertNotIn("chat-model", hidden)
        self.assertIn(".chat-models {", css)

    def test_the_mirror_is_wired_into_selection_sync(self):
        from ui.js_chat import JAVASCRIPT
        self.assertIn("mirrorChatModels();\n  }", JAVASCRIPT)
        self.assertIn("showChatModels(agent);", JAVASCRIPT)


if __name__ == "__main__":
    unittest.main()
