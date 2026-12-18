"""Ekip yazarken yukarı kaydıran kullanıcı en alta geri atılmaz (18 Ara)."""
import unittest

from tests.test_ui_shell import NODE, run_node


@unittest.skipUnless(NODE, "node gerekli")
class FollowBottomTests(unittest.TestCase):
    def follow(self, *args):
        return run_node("return SpeS.followBottom(%s);" % ",".join(str(a).lower() for a in args))

    def test_smallest_upward_move_stops_following(self):
        self.assertFalse(self.follow(True, 500, 490, 10))

    def test_stays_released_until_the_bottom(self):
        self.assertFalse(self.follow(False, 400, 450, 50))
        self.assertTrue(self.follow(False, 450, 500, 0))

    def test_growing_content_keeps_following(self):
        self.assertTrue(self.follow(True, 500, 500, 300))


if __name__ == "__main__":
    unittest.main()
