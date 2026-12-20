"""Arayüzdeki yazı fareyle seçilip kopyalanabilir (20 Ara)."""
import unittest
from unittest.mock import patch

import gui


class TextSelectTests(unittest.TestCase):
    def test_main_window_allows_text_selection(self):
        class Stop(Exception):
            pass

        with patch.object(gui.webview, "create_window", side_effect=Stop) as create:
            with self.assertRaises(Stop):
                gui.SpeSUI()
        self.assertIs(create.call_args.kwargs["text_select"], True)

    def test_copy_button_is_in_the_page(self):
        self.assertIn('id="copyBtn"', gui._HTML)


if __name__ == "__main__":
    unittest.main()
