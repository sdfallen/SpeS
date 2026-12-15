"""Fides drives the screen with Codex's own computer use (15 Dec 2026).

Ali: "Fides te aç ama ping olmaması için SpeS ile optimize et." When Fides is the desktop
operator and the Codex desktop app's computer-use server is set up, the run keeps that server
(and spes_desktop for task_context/task_message) and skips SpeS's observe/approve/act hops.
Without it SpeS falls back to its own tools at once and remembers that for a while.
"""
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import core.natural_desktop as nd
from core.codex_runtime import CodexRuntime, ComputerUseUnavailable
from core.desktop_broker import DesktopBroker
from core.natural_desktop import OWN_CONTROL_INSTRUCTIONS, SOLO_NOTE, NaturalDesktopTask
from tests import test_codex_runtime as codex_tests
from tests.test_chat_coordination import MODELS
from tests.test_desktop_broker import FakeBackend

STREAM = '{"type":"turn.completed","usage":{}}\n'
CONNECTION = {"url": "http://127.0.0.1:1234/tool", "token": "secret-capability"}


def listing(**servers):
    """A fake `codex mcp list --json`: name -> enabled."""
    body = json.dumps([{"name": n.replace("_dash_", "-"), "enabled": e} for n, e in servers.items()])
    return SimpleNamespace(returncode=0, stdout=body, stderr="")


class RuntimeOwnComputerUseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.exe = self.root / "codex.exe"; self.exe.touch()

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, listings, **options):
        runtime = CodexRuntime(self.exe)
        with patch("core.codex_runtime.subprocess.run", side_effect=listings) as probe, \
                patch("core.codex_runtime.subprocess.Popen",
                      return_value=codex_tests.FakeProcess(STREAM)) as popen:
            run = runtime.start("merhaba", self.root, **options)
            for _ in range(200):
                if runtime.get(run["id"])["status"] in runtime.TERMINAL:
                    break
                time.sleep(0.01)
        return runtime, probe, popen

    def test_own_computer_use_is_kept_and_other_plugins_still_go(self):
        _, probe, popen = self.start(
            [listing(spes_desktop=True, computer_dash_use=False, node_repl=True),
             listing(spes_desktop=True, computer_dash_use=True)],
            desktop_connection=CONNECTION, own_computer_use=True)
        joined = " ".join(popen.call_args.args[0])
        self.assertIn("features.computer_use=true", joined)
        self.assertIn("features.plugins=true", joined)
        self.assertNotIn("features.computer_use=false", joined)
        self.assertIn("mcp_servers.computer-use.enabled=true", joined)
        self.assertIn("mcp_servers.node_repl.enabled=false", joined)
        self.assertNotIn("mcp_servers.spes_desktop.enabled=false", joined)
        # The shell and the rest of the cut stay off; SpeS's own sandbox stays read-only.
        self.assertIn("features.shell_tool=false", joined)
        self.assertIn("read-only", joined)
        self.assertNotIn("secret-capability", joined)
        # Same flags for the probe and the run; two listings, as on the ordinary desktop path.
        self.assertIn("features.computer_use=true", " ".join(probe.call_args_list[0].args[0]))
        self.assertEqual(probe.call_count, 2)

    def test_enabled_server_with_nothing_extra_costs_one_listing(self):
        _, probe, popen = self.start([listing(spes_desktop=True, computer_dash_use=True)],
                                     desktop_connection=CONNECTION, own_computer_use=True)
        self.assertEqual(probe.call_count, 1)
        self.assertNotIn(".enabled=", " ".join(popen.call_args.args[0]))

    def test_missing_setup_is_reported_before_any_record(self):
        runtime = CodexRuntime(self.exe)
        with patch("core.codex_runtime.subprocess.run", side_effect=[listing(spes_desktop=True, node_repl=True)]), \
                patch("core.codex_runtime.subprocess.Popen") as popen:
            with self.assertRaises(ComputerUseUnavailable):
                runtime.start("merhaba", self.root, desktop_connection=CONNECTION, own_computer_use=True)
        popen.assert_not_called()
        self.assertEqual(runtime._runs, {})

    def test_server_that_will_not_switch_on_refuses_the_start(self):
        runtime = CodexRuntime(self.exe)
        with patch("core.codex_runtime.subprocess.run",
                   side_effect=[listing(spes_desktop=True, computer_dash_use=False),
                                listing(spes_desktop=True, computer_dash_use=False)]), \
                patch("core.codex_runtime.subprocess.Popen") as popen:
            with self.assertRaises(RuntimeError):
                runtime.start("merhaba", self.root, desktop_connection=CONNECTION, own_computer_use=True)
        popen.assert_not_called()

    def test_only_the_read_only_desktop_operator_may_ask(self):
        runtime = CodexRuntime(self.exe)
        for options in ({"own_computer_use": True},  # no desktop connection
                        {"own_computer_use": True, "desktop_connection": CONNECTION, "sandbox": "danger-full-access"},
                        {"own_computer_use": True, "tool_guard": True},
                        {"own_computer_use": True, "desktop_connection": CONNECTION, "web": True}):
            with self.subTest(options=options), patch("core.codex_runtime.subprocess.run") as probe:
                with self.assertRaises((ValueError, PermissionError)):
                    runtime.start("merhaba", self.root, **options)
                probe.assert_not_called()

    def test_ordinary_desktop_run_still_disables_computer_use(self):
        _, _, popen = self.start([listing(spes_desktop=True, computer_dash_use=True),
                                  listing(spes_desktop=True)], desktop_connection=CONNECTION)
        joined = " ".join(popen.call_args.args[0])
        self.assertIn("features.computer_use=false", joined)
        self.assertIn("mcp_servers.computer-use.enabled=false", joined)


class Runtime:
    TERMINAL = {"completed", "failed", "cancelled"}
    executable = "test-runtime.exe"

    def __init__(self, own=True, missing=False):
        self.started = []
        self.supports_own_computer_use = own
        self.missing = missing

    def probe(self):
        return {"ready": True}

    def start(self, prompt, workspace, **opts):
        if opts.get("own_computer_use") and self.missing:
            raise ComputerUseUnavailable("yok")
        self.started.append((prompt, workspace, opts))
        return {"id": "run%d" % len(self.started), "status": "running"}

    def get(self, rid):
        return {"id": rid, "status": "running"}

    def cancel(self, rid):
        pass


class DesktopTaskOwnControlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.overlay = patch("core.natural_desktop.overlay_manager")
        self.overlay.start()
        nd._own_control_missing_until = 0.0
        self.tasks = []

    def tearDown(self):
        for task in self.tasks:
            task.stop()
        nd._own_control_missing_until = 0.0
        self.overlay.stop()
        self.temp.cleanup()

    def task(self, codex):
        backend = FakeBackend()
        desktop = SimpleNamespace(broker=DesktopBroker(backend), windows=backend.windows)
        squad = Mock(initialized=True)
        squad.create_task.return_value = {"id": "task"}
        squad.receive.return_value = []
        task = NaturalDesktopTask(
            desktop, lambda *a: None,
            factories={"codex": lambda: codex, "antigravity": Runtime, "claude": Runtime},
            squad_factory=lambda p: squad, evidence_root=self.root / ("evidence%d" % len(self.tasks)))
        self.tasks.append(task)
        return task

    def start(self, task):
        with patch("core.natural_desktop.subprocess.run", return_value=SimpleNamespace(returncode=0)), \
                patch("core.natural_desktop.ensure_antigravity_tool_grants"), \
                patch("core.natural_desktop.write_operator_hooks"):
            return task.start("Fides, Hesap Makinesi'nde 12*7 yap", {"path": str(self.root)}, "chat", MODELS,
                              solo_operator="codex")

    def test_fides_uses_its_own_control_with_one_start(self):
        codex = Runtime()
        task = self.task(codex)
        self.start(task)
        self.assertEqual(len(codex.started), 1)
        prompt, _, opts = codex.started[0]
        self.assertTrue(opts["own_computer_use"])
        self.assertEqual(opts["sandbox"], "read-only")
        self.assertIn("desktop_connection", opts)
        self.assertTrue(prompt.startswith(OWN_CONTROL_INSTRUCTIONS))
        self.assertIn(SOLO_NOTE, prompt)
        self.assertIn("12*7", prompt)
        self.assertIn("Do NOT use SpeS's screen tools", prompt)
        self.assertTrue(task.job["own_control"])
        self.assertTrue(any("kendi bilgisayar kontrolüyle" in e.get("content", "") for e in task.job["events"]))

    def test_missing_setup_falls_back_at_once_and_is_remembered(self):
        codex = Runtime(missing=True)
        task = self.task(codex)
        self.start(task)
        self.assertEqual(len(codex.started), 1)
        prompt, _, opts = codex.started[0]
        self.assertNotIn("own_computer_use", opts)
        self.assertNotIn(OWN_CONTROL_INSTRUCTIONS, prompt)
        self.assertIn("Use ONLY the supplied spes_desktop MCP tools", prompt)
        self.assertFalse(task.job.get("own_control"))
        self.assertFalse(nd.own_control_enabled())
        task.stop()
        # The next task does not ask Codex again for a while.
        codex2 = Runtime()
        self.start(self.task(codex2))
        self.assertNotIn("own_computer_use", codex2.started[0][2])
        self.assertTrue(nd.own_control_enabled(now=time.time() + nd.OWN_CONTROL_RETRY_SECONDS + 1))

    def test_switch_turns_it_off(self):
        codex = Runtime()
        with patch.dict("os.environ", {"SPES_CODEX_OWN_CONTROL": "0"}):
            self.start(self.task(codex))
        self.assertNotIn("own_computer_use", codex.started[0][2])

    def test_other_runtimes_and_agents_are_unchanged(self):
        codex = Runtime(own=False)
        self.start(self.task(codex))
        self.assertNotIn("own_computer_use", codex.started[0][2])
        gemini = Runtime()
        task = self.task(Runtime())
        task.factories["antigravity"] = lambda: gemini
        with patch("core.natural_desktop.subprocess.run", return_value=SimpleNamespace(returncode=0)), \
                patch("core.natural_desktop.ensure_antigravity_tool_grants"), \
                patch("core.natural_desktop.write_operator_hooks"):
            task.start("Eos, Not Defteri'ni aç", {"path": str(self.root)}, "chat", MODELS, solo_operator="antigravity")
        self.assertNotIn("own_computer_use", gemini.started[0][2])

    def test_stop_cancels_the_own_control_run(self):
        codex = Runtime()
        codex.cancel = Mock()
        task = self.task(codex)
        self.start(task)
        task.stop("cancelled")
        codex.cancel.assert_called()


if __name__ == "__main__":
    unittest.main()
