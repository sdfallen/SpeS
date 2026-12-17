"""Repair plan panel (docs/INTEGRATION_REQUEST_REPAIR_PLAN_UI_20261110.md).

Runs the shipped panel code in Node with a minimal DOM. The host previews, registers and decides;
the panel only collects user values, requires a matching preview and never renders host text as HTML.
"""
import unittest
import subprocess
from unittest.mock import patch

import gui

class RepairPlanPanelTests(unittest.TestCase):
    def assertJs(self, checks):
        result = run(checks)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)









    # Codex review 10 Nov (P2-1): a late answer must not paint or clear another conversation.

    # Gemini review 10 Nov (P2-1): the context is checked BEFORE the register IPC, not only after.


    # Live gate 3 (11 Nov): the chip said "hazır" for the whole turn.



    # Codex review 10 Nov (P2-2): counts are whole numbers or refused, never rounded.

    # Gate 4 (11 Nov): isolated host tests can use a user-approved dependency folder.


    def test_bridge_sends_only_valid_whitelisted_fields(self):
        api = gui.Api()
        good = {"conversation_id": "c1", "provider": "antigravity", "test_files": [" a.py ", ""],
                "support_files": ["  ", "fx.json"], "expected_tests": 8, "python_executable": "  ",
                "max_repairs": 3, "python_site_packages": " C:\\venv\\Lib\\site-packages ", "extra": "drop me"}
        with patch.object(gui, "ipc_send", return_value={"status": "ok", "data": {}}) as send:
            api.repair_plan_preview(good)
            api.repair_plan_preview({k: v for k, v in good.items() if k != "support_files"})
            api.repair_plan_register("pv1", "yes")
            api.repair_plan_register("pv1", True)
            api.repair_plan_clear("c1")
        self.assertEqual(send.call_args_list[0].args, ("repair_plan_preview", {
            "conversation_id": "c1", "provider": "antigravity", "test_files": ["a.py"], "support_files": ["fx.json"],
            "expected_tests": 8, "python_executable": None, "max_repairs": 3,
            "python_site_packages": "C:\\venv\\Lib\\site-packages"}))
        self.assertEqual(send.call_args_list[1].args[1]["support_files"], [])  # omitted optional list
        self.assertEqual(send.call_args_list[2].args, ("repair_plan_register", {"preview_id": "pv1", "confirm": False}))
        self.assertEqual(send.call_args_list[3].args, ("repair_plan_register", {"preview_id": "pv1", "confirm": True}))
        self.assertEqual(send.call_args_list[4].args, ("repair_plan_clear", {"conversation_id": "c1"}))
        with patch.object(gui, "ipc_send", side_effect=RuntimeError("down")):
            self.assertEqual(api.repair_plan_preview(good)["status"], "error")

    # Codex review 10 Nov (P2-3): malformed input is refused before IPC, not turned into another plan.
    def test_bridge_fails_closed_without_ipc(self):
        api = gui.Api()
        good = {"conversation_id": "c1", "provider": "codex", "test_files": ["a.py"], "support_files": [],
                "expected_tests": 8, "python_executable": None, "max_repairs": 2}
        bad = [None, "x", {**good, "provider": "evil"}, {**good, "conversation_id": ""},
               {**good, "test_files": []}, {**good, "test_files": ["a.py", 3]}, {**good, "test_files": "a.py"},
               {**good, "support_files": "x"}, {**good, "support_files": [f"s{i}.json" for i in range(65)]},
               {**good, "support_files": ["ok.json", None]}, {**good, "expected_tests": "8"},
               {**good, "expected_tests": True}, {**good, "expected_tests": 0}, {**good, "expected_tests": 1.5},
               {**good, "max_repairs": 9}, {**good, "python_executable": 5},
               {**good, "python_site_packages": 5}, {**good, "python_site_packages": ["C:/x"]}]
        with patch.object(gui, "ipc_send") as send:
            for values in bad:
                result = api.repair_plan_preview(values)
                self.assertEqual(result["status"], "error", values)
                self.assertIsInstance(result["data"], str)
            self.assertEqual(api.repair_plan_register("", True)["status"], "error")
            self.assertEqual(api.repair_plan_register(None, True)["status"], "error")
            self.assertEqual(api.repair_plan_clear(None)["status"], "error")
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
