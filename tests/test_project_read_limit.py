"""project_read 100 MB'a kadar dosyayı belleğe almadan okur (20 Ara)."""
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from unittest.mock import patch

from core import project_read_mcp as reader_mod
from core.project_read_mcp import ProjectReader


class ReadLimitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.reader = ProjectReader(self.root)

    def test_limit_is_100_mb(self):
        self.assertEqual(reader_mod.MAX_FILE_BYTES, 100 * 1024 * 1024)

    def test_large_file_is_paged_without_loading_it(self):
        (self.root / "big.txt").write_bytes(b"satir veri veri veri\r\n" * 400_000)  # ~8.8 MB
        tracemalloc.start()
        self.addCleanup(tracemalloc.stop)
        out = self.reader.read("big.txt", 399_999, 400)
        self.assertLess(tracemalloc.get_traced_memory()[1], 4 * 1024 * 1024)
        self.assertEqual(out.splitlines(), ["big.txt (400000 lines)", "399999: satir veri veri veri",
                                            "400000: satir veri veri veri"])

    def test_one_huge_line_is_cut_and_counts_once(self):
        (self.root / "min.js").write_text("a" * 300_000 + "\nson", encoding="utf-8")
        lines = self.reader.read("min.js").splitlines()
        self.assertEqual((lines[0], len(lines[1]), lines[2]), ("min.js (2 lines)", len("1: ") + 2000, "2: son"))

    def test_every_page_start_matches_plain_splitting(self):
        for body in ("", "a", "a\n", "a\nb", "a\n\nç\n", "\n"):
            (self.root / "t.txt").write_bytes(body.encode("utf-8"))
            want = body.splitlines()
            for start in range(1, len(want) + 3):
                with self.subTest(body=body, start=start):
                    out = self.reader.read("t.txt", start, 1).split("\n")
                    self.assertEqual(out[0], f"t.txt ({len(want)} lines)")
                    self.assertEqual(out[1], f"{start}: {want[start - 1]}" if start <= len(want) else "")

    def test_files_over_the_limit_are_still_refused(self):
        (self.root / "a.txt").write_text("x" * 50, encoding="utf-8")
        with patch.object(reader_mod, "MAX_FILE_BYTES", 10), self.assertRaisesRegex(ValueError, "too large"):
            self.reader.read("a.txt")

    def test_search_skips_files_over_its_own_limit(self):
        (self.root / "a.txt").write_text("aranan", encoding="utf-8")
        with patch.object(reader_mod, "MAX_SEARCH_FILE_BYTES", 3):
            self.assertEqual(self.reader.search("aranan"),
                             "(no matches)\n… (1 file(s) too large to search: a.txt)")
        self.assertIn("a.txt:1", self.reader.search("aranan"))


    def test_search_line_numbers_match_read(self):
        (self.root / "a.py").write_bytes(b"x = 1\r\n\x0c\r\ndef hedef():\r\n    pass\r\n")
        (self.root / "mac.txt").write_bytes(b"bir\riki\rhedef\r")
        hits = self.reader.search("hedef").split("\n")
        self.assertEqual(hits, ["a.py:3: def hedef():", "mac.txt:1: bir\riki\rhedef"])
        self.assertEqual(self.reader.read("a.py", 3, 1).split("\n")[1], "3: def hedef():")
        self.assertIn("hedef", self.reader.read("mac.txt", 1, 1).split("\n")[1])

if __name__ == "__main__":
    unittest.main()
