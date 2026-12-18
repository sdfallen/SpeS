"""desktop_act_steps (several inputs in one model turn) and the smaller screenshot."""
import base64
import io
import json
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from core.desktop_broker import MAX_ACT_STEPS, DesktopBroker, _title_changed
from core.desktop_mcp import TOOLS, handle
from tests.test_desktop_broker import FakeBackend


def key(name):
    return {"action": "key", "x": None, "y": None, "text": None, "key": name, "seconds": None, "ref": None, "ui_action": None}


class StepBackend(FakeBackend):
    """Records each input; a hook can change the window between two inputs."""
    def __init__(self):
        super().__init__()
        self.after_act = None
    def act(self, target, observation, args):
        if args.get("key") == "fail":
            raise PermissionError("refused by the backend")
        super().act(target, observation, args)
        if self.after_act:
            self.after_act(len(self.actions))


class ActStepsBrokerTests(unittest.TestCase):
    def setUp(self):
        self.backend = StepBackend(); self.now = 0
        self.broker = DesktopBroker(self.backend, clock=lambda: self.now)
        self.observes = 0
        observe = self.backend.observe
        def counting(target):
            self.observes += 1
            return observe(target)
        self.backend.observe = counting
    def tearDown(self): self.broker.close()

    def start(self):
        token = self.broker.grant(1, "codex", confirmed=True)["token"]
        return token, self.broker.call(token, {"name": "desktop_focus"})

    def steps(self, token, snapshot, steps):
        return self.broker.call(token, {"name": "desktop_act_steps", "arguments": {"snapshot_id": snapshot, "steps": steps}})

    def test_runs_every_step_in_order_with_one_fresh_observation(self):
        token, first = self.start()
        observed = self.observes
        result = self.steps(token, first["snapshot_id"], [key("1"), key("2"), key("enter")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1", "2", "enter"])
        self.assertEqual(result["sequence"], {"steps_done": 3, "steps_sent": 3})
        self.assertEqual(self.observes, observed + 1)  # one observation for the whole sequence
        self.assertNotEqual(result["snapshot_id"], first["snapshot_id"])
        self.assertEqual(self.broker.status()["actions"], 3)
        self.assertFalse(result["goal_verified"])

    def test_snapshot_is_single_use_and_must_be_fresh(self):
        token, first = self.start()
        self.steps(token, first["snapshot_id"], [key("tab")])
        with self.assertRaises(PermissionError):
            self.steps(token, first["snapshot_id"], [key("tab")])
        token2 = token
        fresh = self.broker.call(token2, {"name": "desktop_observe"})
        self.now += 16
        with self.assertRaisesRegex(PermissionError, "Stale"):
            self.steps(token2, fresh["snapshot_id"], [key("tab")])
        self.assertEqual(len(self.backend.actions), 1)

    def test_only_the_first_step_may_be_a_pixel_click(self):
        token, first = self.start()
        click = dict(key("x"), action="click", key=None, x=5, y=5)
        with self.assertRaisesRegex(ValueError, "first step"):
            self.steps(token, first["snapshot_id"], [key("tab"), click])
        self.assertEqual(self.backend.actions, [])  # nothing was sent
        fresh = self.broker.call(token, {"name": "desktop_observe"})
        self.steps(token, fresh["snapshot_id"], [click, key("enter")])
        self.assertEqual([a["action"] for a in self.backend.actions], ["click", "key"])

    def test_step_count_is_bounded(self):
        token, first = self.start()
        with self.assertRaises(ValueError):
            self.steps(token, first["snapshot_id"], [key("tab")] * (MAX_ACT_STEPS + 1))
        fresh = self.broker.call(token, {"name": "desktop_observe"})
        with self.assertRaises(ValueError):
            self.steps(token, fresh["snapshot_id"], [])
        self.assertEqual(self.backend.actions, [])

    def test_a_refused_first_step_is_an_error(self):
        token, first = self.start()
        with self.assertRaisesRegex(PermissionError, "refused"):
            self.steps(token, first["snapshot_id"], [key("fail"), key("tab")])
        self.assertEqual(self.backend.actions, [])

    def test_a_refused_later_step_stops_the_rest(self):
        token, first = self.start()
        result = self.steps(token, first["snapshot_id"], [key("1"), key("fail"), key("2")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1"])
        self.assertEqual(result["sequence"]["steps_done"], 1)
        self.assertIn("refused", result["sequence"]["stopped_early"])

    def test_a_new_title_stops_the_rest(self):
        token, first = self.start()
        def dialog(count):
            if count == 1: self.backend.target["title"] = "Farklı kaydet"
        self.backend.after_act = dialog
        result = self.steps(token, first["snapshot_id"], [key("1"), key("2"), key("3")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1"])
        self.assertEqual(result["sequence"]["stopped_early"], "window title changed")

    def test_unsaved_marker_in_title_is_not_a_new_screen(self):
        self.assertFalse(_title_changed("Adsız - Not Defteri", "*Adsız - Not Defteri"))
        self.assertTrue(_title_changed("Adsız - Not Defteri", "Farklı kaydet"))
        token, first = self.start()
        self.backend.after_act = lambda count: self.backend.target.update(title="*Test")
        result = self.steps(token, first["snapshot_id"], [key("a"), key("b")])
        self.assertEqual(result["sequence"]["steps_done"], 2)

    def test_a_moved_window_stops_the_rest(self):
        token, first = self.start()
        self.backend.after_act = lambda count: self.backend.target.update(rect=[10, 10, 810, 610])
        result = self.steps(token, first["snapshot_id"], [key("1"), key("2")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1"])
        self.assertEqual(result["sequence"]["stopped_early"], "window moved or resized")

    def test_stop_during_the_sequence_sends_nothing_more(self):
        token, first = self.start()
        # stop() sets this event first, without the broker lock, then revokes.
        self.backend.after_act = lambda count: self.broker._input_cancel.set()
        result = self.steps(token, first["snapshot_id"], [key("1"), key("2"), key("3")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1"])
        self.assertEqual(result["sequence"], {"steps_done": 1, "steps_sent": 3, "stopped_early": "stopped"})

    def test_revoked_session_after_the_sequence_reports_the_steps_that_ran(self):
        token, first = self.start()
        def revoke(count):
            if count == 2: self.broker.stop()
        self.backend.after_act = revoke
        with self.assertRaisesRegex(PermissionError, "2 of 3 steps"):
            self.steps(token, first["snapshot_id"], [key("1"), key("2"), key("3")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1", "2"])

    def test_user_takeover_during_the_sequence_ends_it(self):
        token, first = self.start()
        def takeover(count): self.backend.foreground = False
        self.backend.after_act = takeover
        with self.assertRaises(PermissionError):
            self.steps(token, first["snapshot_id"], [key("1"), key("2")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1"])
        self.assertFalse(self.broker.status()["active"])

    def test_steps_count_against_the_action_budget(self):
        token, first = self.start()
        self.broker._session["actions"] = 99
        with self.assertRaises(PermissionError):
            self.steps(token, first["snapshot_id"], [key("1"), key("2")])
        self.assertEqual([a["key"] for a in self.backend.actions], ["1"])
        self.assertFalse(self.broker.status()["active"])


class ActStepsSchemaTests(unittest.TestCase):
    def test_schema_is_strict_and_each_step_is_flat(self):
        schema = next(t["inputSchema"] for t in TOOLS if t["name"] == "desktop_act_steps")
        self.assertEqual(set(schema["required"]), set(schema["properties"]))
        self.assertFalse(schema["additionalProperties"])
        steps = schema["properties"]["steps"]
        self.assertEqual(steps["maxItems"], MAX_ACT_STEPS)
        item = steps["items"]
        self.assertEqual(set(item["required"]), set(item["properties"]))
        self.assertFalse(item["additionalProperties"])
        act = next(t["inputSchema"] for t in TOOLS if t["name"] == "desktop_act")
        self.assertEqual(set(item["properties"]), set(act["properties"]) - {"snapshot_id"})

    def test_image_keeps_its_real_type(self):
        result = handle({"method": "tools/call", "params": {"name": "desktop_observe"}},
                        lambda _: {"observation": {"image_base64": "JPG", "image_mime": "image/jpeg", "width": 800}})
        self.assertEqual(result["content"][1], {"type": "image", "data": "JPG", "mimeType": "image/jpeg"})
        self.assertNotIn("image_mime", result["content"][0]["text"])
        old = handle({"method": "tools/call", "params": {"name": "desktop_observe"}},
                     lambda _: {"observation": {"image_base64": "PNG"}})
        self.assertEqual(old["content"][1]["mimeType"], "image/png")


class ScreenshotTests(unittest.TestCase):
    def test_wide_window_is_sent_as_smaller_jpeg(self):
        from PIL import Image
        from core.desktop_native import SCREENSHOT_MAX_WIDTH, encode_screenshot
        image = Image.new("RGBA", (2160, 1350), (30, 60, 90, 255))
        encoded, mime, width, height = encode_screenshot(image)
        self.assertEqual(mime, "image/jpeg")
        self.assertEqual((width, height), (SCREENSHOT_MAX_WIDTH, 800))
        decoded = Image.open(io.BytesIO(base64.b64decode(encoded)))
        self.assertEqual((decoded.format, decoded.size), ("JPEG", (width, height)))

    def test_small_window_keeps_its_size(self):
        from PIL import Image
        from core.desktop_native import encode_screenshot
        _, _, width, height = encode_screenshot(Image.new("RGB", (640, 480)))
        self.assertEqual((width, height), (640, 480))

    def test_image_pixels_map_back_to_window_pixels(self):
        from core.desktop_native import image_to_window
        observation = {"width": 2160, "height": 1350, "image_width": 1280, "image_height": 800}
        self.assertEqual(image_to_window(0, 0, observation), (0, 0))
        self.assertEqual(image_to_window(640, 400, observation), (1080, 675))
        self.assertEqual(image_to_window(1279, 799, observation), (2159, 1349))
        self.assertEqual(image_to_window(5, 7, {"width": 800, "height": 600}), (5, 7))

    def test_click_on_a_downscaled_image_lands_on_the_window_pixel(self):
        from core.desktop_native import NativeDesktopBackend
        backend = NativeDesktopBackend()
        desktop = MagicMock()
        @contextmanager
        def scope(): yield desktop
        user32 = MagicMock()
        user32.GetAncestor.return_value = 1
        mouse = MagicMock()
        observation = {"width": 1600, "height": 1000, "image_width": 1280, "image_height": 800, "image_base64": "jpg"}
        with patch.object(backend.controller, "_desktop", scope), \
             patch.object(backend, "is_foreground", return_value=True), \
             patch.object(backend, "_safe_controls"), \
             patch.object(backend, "_before_input"), \
             patch.object(backend, "_user32", return_value=user32), \
             patch.object(backend.controller, "_describe", return_value={"name": "TEST BUTTON", "password": False}), \
             patch.dict("sys.modules", {"pyautogui": mouse}):
            backend.act({"handle": 1, "rect": [100, 200, 1700, 1200]}, observation, {"action": "click", "x": 640, "y": 400})
            mouse.click.assert_called_once_with(100 + 800, 200 + 500)
            mouse.click.reset_mock()
            with self.assertRaises(ValueError):  # outside the image the model saw
                backend.act({"handle": 1, "rect": [100, 200, 1700, 1200]}, observation, {"action": "click", "x": 1300, "y": 10})
            mouse.click.assert_not_called()


if __name__ == "__main__":
    unittest.main()
