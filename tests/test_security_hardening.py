"""Regression tests for the December 2026 security review fixes.

Each class covers one fix: the phone path stays read-only, keyboard/mouse and
open-address tools need approval, the IPC client talks only to its own
listener, saved keys are protected and one key cannot add other .env lines,
the phone page and gateway hold their limits, and the app page carries a policy.
"""
import json
import os
import re
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock, patch

import assistant
import config
import gui
import main
import mobile_server
from core import local_ipc, secret_store
from core.shutdown import ShutdownCoordinator, reset_shutdown_coordinator
from ui import document


def _wait_until(predicate, seconds=10.0):
    """Poll until ``predicate()`` holds; the work under test sets it, never a fixed sleep."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(.01)
    return predicate()


class _Chat:
    def __init__(self):
        self.sent = []

    def send_message(self, text, **kwargs):
        self.sent.append((text, kwargs))
        return {"conversation_id": "c1"}


class _Assistant:
    def __init__(self):
        self.chat = MagicMock(return_value="desktop answer")

    def health_status(self):
        return {"llm": {"provider": "test"}, "safe_mode": False}

    def list_tasks(self):
        return []

    def drain_ui_events(self):
        return []


class PhoneStaysReadOnlyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.access = patch.object(mobile_server, "ACCESS_FILE", Path(self.directory.name) / "access.json")
        self.access.start()
        self.chat = _Chat()
        self.desktop = _Assistant()
        self.gateway = mobile_server.MobileGateway(self.desktop, port=0, agent_chat=lambda: self.chat)
        self.thread = threading.Thread(target=self.gateway.start, daemon=True)
        self.thread.start()
        self.assertTrue(_wait_until(lambda: self.gateway._server is not None))
        self.port = self.gateway._server.server_address[1]

    def tearDown(self):
        self.gateway.stop()
        self.thread.join(timeout=10)
        self.access.stop()
        self.directory.cleanup()

    def request(self, path, *, token="", payload=None, headers=None):
        all_headers = {"Authorization": "Bearer " + token, **(headers or {})}
        data = None
        if payload is not None:
            all_headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode()
        return urllib.request.urlopen(urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", headers=all_headers, data=data), timeout=5)

    def test_phone_chat_goes_to_the_read_only_team_path_never_the_desktop_assistant(self):
        for path, text in (("/api/chat", "run_command('del x')"), ("/api/chat", "onayla 123456"),
                           ("/api/send", "özetle")):
            with self.subTest(path=path, text=text):
                with self.request(path, token=self.gateway.token, payload={"message": text}) as response:
                    self.assertTrue(json.loads(response.read())["accepted"])
        self.desktop.chat.assert_not_called()
        self.assertEqual([text for text, _ in self.chat.sent], ["run_command('del x')", "onayla 123456", "özetle"])
        for _, kwargs in self.chat.sent:
            for flag in ("write", "confirm_write", "full_access"):
                self.assertNotIn(flag, kwargs)

    def test_page_offers_no_approval_keeps_the_key_per_session_and_runs_only_its_own_script(self):
        with self.request("/") as response:
            policy = response.headers["Content-Security-Policy"]
            page = response.read().decode("utf-8")
        self.assertNotIn("'onayla '", page)
        self.assertNotIn("textContent='Onayla'", page)
        self.assertNotIn("api('chat'", page)
        self.assertNotIn("localStorage.setItem", page)
        self.assertIn("sessionStorage.setItem('spes_mobile_token'", page)
        # 13 Dec: a key the phone kept under the app's former name (Quartz) is still cleared.
        self.assertIn("localStorage.removeItem('quartz_mobile_token')", page)
        nonce = re.search(r'<script nonce="([^"]+)">', page).group(1)
        self.assertNotEqual(nonce, "@@NONCE@@")
        self.assertIn("script-src 'nonce-" + nonce + "'", policy)
        for part in ("default-src 'none'", "frame-ancestors 'none'", "form-action 'none'", "base-uri 'none'"):
            self.assertIn(part, policy)
        with self.request("/") as second:
            self.assertNotIn(nonce, second.read().decode("utf-8"))

    def test_wrong_keys_from_one_phone_do_not_lock_out_another_behind_tailscale(self):
        for _ in range(13):
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.request("/api/health", token="wrong", headers={"X-Forwarded-For": "100.64.0.9"})
            error.exception.close()
        with self.request("/api/health", token=self.gateway.token,
                          headers={"X-Forwarded-For": "100.64.0.10"}) as response:
            self.assertEqual(response.status, 200)
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/health", token=self.gateway.token, headers={"X-Forwarded-For": "100.64.0.9"})
        self.assertEqual(error.exception.code, 401)
        error.exception.close()


class InputControlNeedsApprovalTests(unittest.TestCase):
    def test_keyboard_mouse_clipboard_and_open_tools_need_approval(self):
        for name in ("type_text", "press_keys", "type_and_enter", "hotkey", "mouse_click",
                     "clipboard_paste", "set_clipboard", "browser_open_url", "open_url"):
            with self.subTest(tool=name):
                self.assertIn(name, assistant.TOOLS)
                self.assertTrue(assistant.GitHubAssistant._requires_confirmation(name))

    def test_opening_an_app_by_name_is_quick_but_a_program_path_needs_approval(self):
        needs = assistant.GitHubAssistant._requires_confirmation
        self.assertFalse(needs("smart_open", {"target": "steam"}))
        self.assertFalse(needs("smart_open", {"args": ["hesap makinesi"], "kwargs": {}}))
        for path in (r"C:\Users\ali\Downloads\setup.exe", "D:payload.exe", "..\\x.exe", "/tmp/x"):
            with self.subTest(path=path):
                self.assertTrue(needs("smart_open", {"app_name": path}))
                self.assertTrue(needs("smart_open", {"args": [path], "kwargs": {}}))

    def test_model_typed_keys_wait_for_the_user_instead_of_running(self):
        provider = {"name": "test", "model": "fake", "api_key": "x", "base_url": "http://unused"}
        spes = assistant.GitHubAssistant(client=MagicMock(), provider=provider, history=[])
        with patch.object(assistant.GitHubAssistant, "_execute_tool") as execute:
            reply = spes._handle_text_tool_call('type_text("cmd /c whoami")')
        execute.assert_not_called()
        self.assertIn("onayla", reply)
        spes._confirmations.cancel()


class ApprovalModesTests(unittest.TestCase):
    """"Onay ister" is the default; "tam yetki" skips approval for computer use only."""

    def make(self):
        provider = {"name": "test", "model": "fake", "api_key": "x", "base_url": "http://unused"}
        return assistant.GitHubAssistant(client=MagicMock(), provider=provider, history=[])

    def test_every_launch_starts_in_approval_mode_and_the_choice_is_not_saved(self):
        spes = self.make()
        self.assertFalse(spes.health_status()["full_access"])
        with patch.object(assistant.memory, "set_preference") as save:
            self.assertTrue(spes.set_full_access(True))
        save.assert_not_called()
        self.assertTrue(spes.health_status()["full_access"])
        self.assertFalse(self.make().health_status()["full_access"])

    def test_full_access_runs_computer_use_without_asking_but_commands_still_ask(self):
        spes = self.make()
        spes.set_full_access(True)
        with patch.object(assistant.GitHubAssistant, "_execute_tool", return_value="ok") as execute:
            reply = spes._handle_text_tool_call('type_text("merhaba")')
        execute.assert_called_once()
        self.assertNotIn("onayla", reply)
        self.assertFalse(spes._needs_approval("smart_open", {"app_name": r"C:\\Apps\\x.exe"}))
        for name in ("run_command", "delete_file", "system_shutdown", "write_file"):
            with self.subTest(tool=name):
                self.assertTrue(spes._needs_approval(name, {}))
        with patch.object(assistant.GitHubAssistant, "_execute_tool") as execute:
            reply = spes._handle_text_tool_call('run_command("dir")')
        execute.assert_not_called()
        self.assertIn("onayla", reply)
        spes._confirmations.cancel()
        spes.set_full_access(False)
        self.assertTrue(spes._needs_approval("type_text", {}))

    def test_safe_mode_still_blocks_in_full_access(self):
        spes = self.make()
        spes.set_full_access(True)
        spes._safe_mode = True
        with patch.object(assistant.GitHubAssistant, "_execute_tool") as execute:
            reply = spes._handle_text_tool_call('type_text("x")')
        execute.assert_not_called()
        self.assertIn("Güvenli Mod", reply)

    def test_only_the_desktop_window_switches_the_mode(self):
        server = main.IPCServer(assistant=MagicMock())
        server._assistant.set_full_access.side_effect = lambda on: on
        for data, expected in (({"enabled": True}, True), ({"enabled": "true"}, False), ({}, False)):
            with self.subTest(data=data):
                response = server._dispatch({"action": "full_access", "auth": local_ipc.request_token(), "data": data})
                self.assertEqual(response["data"]["enabled"], expected)
        denied = server._dispatch({"action": "full_access", "auth": "wrong", "data": {"enabled": True}})
        self.assertEqual(denied["status"], "error")
        gateway = mobile_server.MobileGateway.__new__(mobile_server.MobileGateway)
        gateway._agent_chat = lambda: MagicMock(store=MagicMock(get_active=lambda: {"id": "c1"}))
        with self.assertRaises(ValueError):
            gateway.act("full_access", {"enabled": True})

    def test_window_explains_the_risk_before_turning_full_access_on(self):
        html = gui._HTML
        for part in ('id="btnFullAccess"', "Bilgisayar kontrolü: onay ister", 'id="fullAccessWarn" hidden',
                     "gizli bir talimat", "her açılışta onaylı modda başlar", 'id="btnFullAccessYes"'):
            self.assertIn(part, html)
        self.assertIn("set_full_access(on)", html)


class IpcTalksOnlyToItsOwnListenerTests(unittest.TestCase):
    def setUp(self):
        reset_shutdown_coordinator()
        local_ipc.unregister_server()

    def tearDown(self):
        local_ipc.unregister_server()
        reset_shutdown_coordinator()

    def test_capability_is_never_sent_while_no_own_listener_is_registered(self):
        with patch.object(gui.socket, "create_connection") as connect:
            response = gui.ipc_send("configure_api", {"provider": "groq", "api_key": "secret-value"})
        connect.assert_not_called()
        self.assertEqual(response["status"], "error")

    def test_listener_port_cannot_be_shared_by_another_program(self):
        server = main.IPCServer(assistant=None, coordinator=ShutdownCoordinator())
        with patch.object(main, "IPC_PORT", 0):
            worker = threading.Thread(target=server.start, daemon=True)
            worker.start()
            self.assertTrue(_wait_until(lambda: local_ipc.server_port() is not None))
        port = local_ipc.server_port()
        squatter = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            squatter.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            with self.assertRaises(OSError):
                squatter.bind(("127.0.0.1", port))
        finally:
            squatter.close()
            server.stop()
            worker.join(timeout=10)
        self.assertFalse(worker.is_alive())
        self.assertIsNone(local_ipc.server_port())

    def test_a_taken_port_is_refused_and_not_registered(self):
        holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        local_ipc.prepare_listener(holder)
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        try:
            server = main.IPCServer(assistant=None, coordinator=ShutdownCoordinator())
            with patch.object(main, "IPC_PORT", holder.getsockname()[1]), self.assertRaises(OSError):
                server.start()
            self.assertIsNone(local_ipc.server_port())
        finally:
            holder.close()


class SavedKeysTests(unittest.TestCase):
    def test_a_key_with_a_line_break_cannot_add_other_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(config, "BASE_DIR", directory):
                for bad in ("gsk-a\nLLM_PROVIDER=github", "gsk-a\rX=1", "gsk\x00", "", "   "):
                    with self.subTest(key=repr(bad)), self.assertRaises(ValueError):
                        config.save_api_key("groq", bad)
            self.assertFalse((Path(directory) / ".env").exists())

    def test_saved_keys_read_back_and_older_plain_keys_are_protected_on_the_next_save(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory) / ".env"
            env.write_text("VOICE_LANGUAGE=tr-TR\nNVIDIA_API_KEY=\"nvapi-older-plain\"\n", encoding="utf-8")
            with patch.object(config, "BASE_DIR", directory):
                config.save_api_key("groq", "gsk-new-secret-value")
            values = dict(line.split("=", 1) for line in env.read_text(encoding="utf-8").splitlines())
        self.assertEqual(values["VOICE_LANGUAGE"], "tr-TR")
        self.assertEqual(secret_store.reveal(values["GROQ_API_KEY"]), "gsk-new-secret-value")
        self.assertEqual(secret_store.reveal(values["NVIDIA_API_KEY"]), "nvapi-older-plain")
        if secret_store.available():
            self.assertTrue(values["GROQ_API_KEY"].startswith(secret_store.PREFIX))
            self.assertTrue(values["NVIDIA_API_KEY"].startswith(secret_store.PREFIX))

    def test_protected_values_are_unlocked_into_the_environment(self):
        protected = secret_store.protect("gsk-unlock-me")
        with patch.dict(os.environ, {"GROQ_API_KEY": protected}):
            config._reveal_saved_secrets()
            self.assertEqual(os.environ["GROQ_API_KEY"], "gsk-unlock-me")
        with patch.dict(os.environ, {"GROQ_API_KEY": secret_store.PREFIX + "not-base64!"}):
            config._reveal_saved_secrets()
            self.assertEqual(os.environ["GROQ_API_KEY"], "")

    @unittest.skipUnless(secret_store.available(), "DPAPI exists only on Windows")
    def test_dpapi_round_trip_keeps_the_secret_out_of_the_stored_text(self):
        protected = secret_store.protect("gsk-round-trip-ünlü")
        self.assertTrue(protected.startswith(secret_store.PREFIX))
        self.assertNotIn("round-trip", protected)
        self.assertEqual(secret_store.reveal(protected), "gsk-round-trip-ünlü")

    def test_phone_device_key_survives_and_older_plain_key_is_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            access = Path(directory) / "access.json"
            older = "k" * 43
            access.write_text(json.dumps({"token": older, "created_at": 1}), encoding="utf-8")
            with patch.object(mobile_server, "ACCESS_FILE", access):
                gateway = mobile_server.MobileGateway(_Assistant(), port=0)
                self.assertEqual(gateway.token, older)
                stored = json.loads(access.read_text(encoding="utf-8"))["token"]
                self.assertEqual(secret_store.reveal(stored), older)
                if secret_store.available():
                    self.assertNotIn(older, access.read_text(encoding="utf-8"))
                again = mobile_server.MobileGateway(_Assistant(), port=0)
                self.assertEqual(again.token, older)


class AppPagePolicyTests(unittest.TestCase):
    def test_app_page_blocks_plugins_base_rewrites_and_form_posts(self):
        self.assertIn('<meta http-equiv="Content-Security-Policy"', document.DOCUMENT_HEAD)
        for part in ("object-src 'none'", "base-uri 'none'", "form-action 'none'"):
            self.assertIn(part, document.DOCUMENT_POLICY)
        self.assertTrue(gui._HTML.startswith(document.DOCUMENT_HEAD))


if __name__ == "__main__":
    unittest.main()
