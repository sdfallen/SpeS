import unittest
from unittest.mock import patch

import gui


class FakeWindow:
    def __init__(self, width=None, height=None, x=None, y=None):
        self.sizes = []
        self.moves = []
        self.width = width
        self.height = height
        self.x = x
        self.y = y

    def resize(self, width, height):
        self.sizes.append((width, height))
        if self.width is not None:
            self.width = width
        if self.height is not None:
            self.height = height

    def move(self, x, y):
        self.moves.append((x, y))
        if self.x is not None:
            self.x = x
        if self.y is not None:
            self.y = y


class CompactWindowTests(unittest.TestCase):
    def test_voice_system_is_deferred_until_requested(self):
        api = gui.Api()
        self.assertIsNone(api._voice_instance)

    def test_compact_and_full_sizes_are_applied(self):
        api = gui.Api.__new__(gui.Api)
        api._compact = False
        window = FakeWindow()
        with patch.object(gui.webview, "windows", [window]),                 patch("core.ui_window.work_area", return_value=(0, 0, 1920, 1040)):
            self.assertEqual(api.set_compact(True), {"compact": True})
            self.assertEqual(api.set_compact(False), {"compact": False})
        self.assertEqual(window.sizes, [(390, 520), (1160, 740)])
        self.assertEqual(window.moves, [(380, 150)])

    def test_returning_from_compact_fits_a_small_screen(self):
        from core.ui_window import full_window_rect
        width, height, x, y = full_window_rect((0, 0, 1366, 728))
        self.assertLessEqual(x + width, 1366)
        self.assertLessEqual(y + height, 728)



    def test_removed_tool_buttons_stay_removed(self):
        # User, 7 Nov: Ajan merkezi, Açık pencereler, SpeS Mode and Ekran rehberi leave the UI.
        for marker in ('data-action="spes_mode"', 'data-action="windows"', 'id="btnAdvisor"',
                       'id="btnAgentCenter"', "Ajan merkezini aç", "'Açık pencereler'"):
            self.assertNotIn(marker, gui._HTML)
        self.assertNotIn("advisorBtn", gui._HTML)  # No handler left pointing at a removed button.

    def test_local_assistant_operation_card_is_removed(self):
        # Ali, 15 Dec: "Yerel asistan" cards are unnecessary; their scripts must tolerate the absence.
        for marker in ('id="operationStatus"', 'id="btnLearnOperation"', 'id="btnFinishOperation"', 'id="taskList"'):
            self.assertNotIn(marker, gui._HTML)





    def test_mobile_token_is_sent_to_windows_clipboard(self):
        api = gui.Api()
        response = {"status": "ok", "data": {"token": "private-token"}}
        with patch.object(gui, "ipc_send", return_value=response), \
                patch.object(gui.subprocess, "run") as run:
            result = api.copy_mobile_token()
        self.assertEqual(result["status"], "ok")
        run.assert_called_once()
        self.assertEqual(run.call_args.kwargs["input"], "private-token")


if __name__ == "__main__":
    unittest.main()
