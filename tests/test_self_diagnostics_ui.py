"""Frontend and GUI bridge tests for the REA-supported self-diagnostics card."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import gui


class SelfDiagnosticsBridgeTests(unittest.TestCase):
    def test_api_bridge_uses_contract_ipc_actions(self):
        api = gui.Api()
        with patch("gui.ipc_send", return_value={"status": "ok", "data": {"id": "j1"}}) as ipc:
            api.diagnostics_start()
            self.assertEqual(ipc.call_args.args, ("diagnostics_start", {"include_rea": True}))

            api.diagnostics_start(False)
            self.assertEqual(ipc.call_args.args, ("diagnostics_start", {"include_rea": False}))

            api.diagnostics_status()
            self.assertEqual(ipc.call_args.args, ("diagnostics_status", {}))

            api.diagnostics_status("job-42")
            self.assertEqual(ipc.call_args.args, ("diagnostics_status", {"job_id": "job-42"}))

            api.diagnostics_cancel("job-42")
            self.assertEqual(ipc.call_args.args, ("diagnostics_cancel", {"job_id": "job-42"}))

    def test_main_chat_starts_and_cancels_self_diagnostics_without_task_center(self):
        api = gui.Api()
        job = {"id": "diag-1", "state": "running", "phase": "queued", "progress": 0, "checks": [], "verdict": "UNKNOWN"}
        with patch.object(api, "diagnostics_start", return_value={"status": "ok", "data": job}) as start, \
                patch.object(api, "natural_start") as natural:
            res = api.coordination_route("Öz teşhis başlat", "conv-1", "proj-1", {}, "read-only")
            self.assertEqual(res["status"], "ok")
            self.assertTrue(res["data"]["handled"])
            self.assertTrue(res["data"]["diagnostics_started"])
            self.assertEqual(res["data"]["diagnostics"]["id"], "diag-1")
            start.assert_called_once_with(include_rea=True)
            natural.assert_not_called()

        with patch.object(api, "diagnostics_start", return_value={"status": "ok", "data": job}) as start:
            api.coordination_route("REA olmadan öz teşhis başlat", "conv-1", "proj-1", {}, "read-only")
            start.assert_called_once_with(include_rea=False)

        cancelled = {**job, "state": "cancelled", "phase": "done", "progress": 25}
        with patch.object(api, "diagnostics_status", return_value={"status": "ok", "data": job}) as status, \
                patch.object(api, "diagnostics_cancel", return_value={"status": "ok", "data": cancelled}) as cancel:
            res = api.coordination_route("Öz teşhisi durdur", "conv-1", "proj-1", {}, "read-only")
            self.assertTrue(res["data"]["handled"])
            self.assertTrue(res["data"]["diagnostics_cancelled"])
            self.assertEqual(res["data"]["diagnostics"]["state"], "cancelled")
            status.assert_called_once_with()
            cancel.assert_called_once_with("diag-1")

    def test_questions_and_no_tool_prompts_never_trigger_self_diagnostics(self):
        for prompt in (
            "Öz teşhis nedir?",
            '"Öz teşhis başlat" komutu ne işe yarar?',
            "Araç kullanma, öz teşhis başlat",
            "Sadece sohbet edelim; kendini teşhis et",
        ):
            with self.subTest(prompt=prompt):
                api = gui.Api()
                with patch.object(api, "diagnostics_start") as start, patch("gui.ipc_send") as ipc:
                    res = api.coordination_route(prompt, "conv-1", "proj-1", {}, "read-only")
                start.assert_not_called()
                ipc.assert_not_called()
                self.assertEqual(res["data"]["intent"], "conversation")



class SelfDiagnosticsJavaScriptTests(unittest.TestCase):
    def _extract_diag_js(self) -> str:
        start = gui._HTML.index("  // ── Self-Diagnostics (REA-Supported Compact Chat Card) ──")
        end = gui._HTML.index("  safeBtn.addEventListener('click'", start)
        return gui._HTML[start:end]

    def _run_node(self, script: str) -> str:
        # stdin avoids the Windows 32 KB command-line limit as the card JS grows.
        res = subprocess.run(
            ["node", "-"],
            input=script,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout






if __name__ == "__main__":
    unittest.main()
