"""Sohbete eklenen dosyayı Eos da açar, proje gözden kaybolmaz, Fides büyük dosyada arar (20 Ara)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import project_read_mcp as reader_mod
from core.attachments import AttachmentStore, project_files_note, prompt_block, utf8_copies
from core.desktop_mcp import project_read_tool_allowed
from core.project_read_mcp import FILES_DIR, ProjectReader, expected_server
from tests.test_attachments import AgentAccessTests

OLD = "0\r\nLAYER\r\n2\r\nÖLÇÜ\r\n".encode("cp1254")


class Folders(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.project, self.files = self.base / "proje", self.base / "ekler"
        self.project.mkdir()
        self.files.mkdir()


class Utf8CopyTests(Folders):
    def test_an_old_turkish_file_gets_a_copy_and_stays_as_sent(self):
        (self.files / "a.dxf").write_bytes(OLD)
        self.assertEqual(utf8_copies(self.files, [{"path": "a.dxf"}]), ["spes-utf8/a.dxf"])
        self.assertEqual((self.files / "spes-utf8/a.dxf").read_bytes(), OLD.decode("cp1254").encode("utf-8"))
        self.assertEqual((self.files / "a.dxf").read_bytes(), OLD)
        with patch("core.attachments._write_utf8") as again:
            self.assertEqual(utf8_copies(self.files, [{"path": "a.dxf"}]), ["spes-utf8/a.dxf"])
        again.assert_not_called()

    def test_utf8_and_binary_files_get_none(self):
        (self.files / "yeni.txt").write_text("ÖLÇÜ", encoding="utf-8")
        (self.files / "cizim.dwg").write_bytes(b"AC1018\0\0\xd6\xff")
        self.assertEqual(utf8_copies(self.files, [{"path": "yeni.txt"}, {"path": "cizim.dwg"}]), [])
        self.assertFalse((self.files / "spes-utf8").exists())

    def test_a_letter_split_between_blocks_is_still_utf8(self):
        (self.files / "b.txt").write_bytes(b"a" * ((1 << 20) - 1) + "Ö".encode() + b"\n")
        self.assertEqual(utf8_copies(self.files, [{"path": "b.txt"}]), [])

    def test_a_zip_folder_keeps_its_layout_and_a_mixed_file_keeps_good_lines(self):
        (self.files / "paket/alt").mkdir(parents=True)
        (self.files / "paket/alt/k.csv").write_bytes("Şu\n".encode("utf-8") + "Ğ\n".encode("cp1254"))
        self.assertEqual(utf8_copies(self.files, [{"path": "paket/"}]), ["spes-utf8/paket/alt/k.csv"])
        self.assertEqual((self.files / "spes-utf8/paket/alt/k.csv").read_text(encoding="utf-8"), "Şu\nĞ\n")

    def test_a_changed_file_drops_the_stale_copy(self):
        (self.files / "a.txt").write_bytes(OLD)
        utf8_copies(self.files, [{"path": "a.txt"}])
        (self.files / "a.txt").write_text("artık ölçü", encoding="utf-8")
        self.assertEqual(utf8_copies(self.files, [{"path": "a.txt"}]), [])
        self.assertFalse((self.files / "spes-utf8/a.txt").exists())

    def test_only_eos_is_sent_to_the_copy(self):
        batch = {"folder": str(self.files), "items": [{"path": "a.dxf", "kind": "file", "size": 9}]}
        eos = prompt_block(batch, "antigravity", utf8=["spes-utf8/a.dxf"])
        self.assertIn("spes-utf8/a.dxf", eos)
        self.assertNotIn("spes_project", eos, "Eos has no such tools")
        self.assertIn(f"{FILES_DIR}/a.dxf", prompt_block(batch, "codex"))

    def test_a_job_gets_the_copy_too(self):
        store = AttachmentStore(self.base / "depo")
        store.add("c1", "a.dxf", OLD)
        store.take("c1")
        self.assertEqual(store.copy_into("c1", self.project), ["a.dxf"])
        self.assertTrue((self.project / "spes-ekler/spes-utf8/a.dxf").is_file())
        note = project_files_note(self.project)
        self.assertIn("a.dxf", note)
        self.assertIn("spes-ekler/spes-utf8/", note)


class BesideTheProjectTests(Folders):
    def setUp(self):
        super().setUp()
        (self.project / "not.md").write_text("bordür notu", encoding="utf-8")
        (self.files / "a.dxf").write_bytes(OLD)
        self.reader = ProjectReader(self.project, self.files)

    def test_project_and_chat_files_are_both_listed_read_and_searched(self):
        self.assertEqual(self.reader.call("project_list", {}), f"{FILES_DIR}/\nnot.md")
        self.assertEqual(self.reader.call("project_list", {"path": FILES_DIR}), "a.dxf")
        self.assertIn("bordür", self.reader.call("project_read", {"path": "not.md"}))
        self.assertIn("4: ÖLÇÜ", self.reader.call("project_read", {"path": f"{FILES_DIR}/a.dxf"}))
        self.assertIn(f"{FILES_DIR}/a.dxf:4: ÖLÇÜ", self.reader.call("project_search", {"query": "ölçü"}))
        self.assertIn("not.md:1", self.reader.call("project_search", {"query": "bordür"}))

    def test_the_tree_hides_secrets_and_is_cut(self):
        (self.project / ".env").write_text("x", encoding="utf-8")
        (self.project / "alt").mkdir()
        (self.project / "alt/b.txt").write_text("x", encoding="utf-8")
        self.assertEqual(self.reader.tree(), ["not.md", "alt/b.txt"])
        self.assertEqual(len(self.reader.tree(1)), 2)

    def test_the_chat_folder_opens_nothing_else(self):
        (self.base / "gizli.txt").write_text("x", encoding="utf-8")
        for path in (f"{FILES_DIR}/../gizli.txt", f"{FILES_DIR}/{self.base}/gizli.txt", "../gizli.txt"):
            with self.subTest(path), self.assertRaises(ValueError):
                self.reader.call("project_read", {"path": path})

    def test_chat_files_alone_open_with_and_without_the_folder_name(self):
        reader = ProjectReader(self.files, self.files)
        for path in ("a.dxf", f"{FILES_DIR}/a.dxf"):
            self.assertIn("LAYER", reader.call("project_read", {"path": path}))
        self.assertEqual(reader.call("project_search", {"query": "LAYER"}), "a.dxf:2: LAYER")

    def test_the_helper_is_pinned_to_both_folders(self):
        self.assertEqual(expected_server(self.project, self.files)["args"][-3:],
                         ["--project-read-server", str(self.project), str(self.files)])
        self.assertEqual(expected_server(self.project)["args"][-1], str(self.project))

    def test_codex_and_eos_keep_the_project_when_files_are_attached(self):
        service, codex, agy, _ = AgentAccessTests().make_service()
        service.projects.get = lambda _id: {"id": "p", "name": "P", "path": str(self.project)}
        ask = {"project_id": "p", "chat_mode": True, "conversation_only": True, "project_read": True,
               "read_root": str(self.files)}
        service.dispatch_codex("bak", **ask)
        seen = codex.start.call_args.kwargs
        self.assertEqual((seen["project_read"], seen["project_files"]), (str(self.project), str(self.files)))
        with patch("core.chat_coordination.write_project_read_hooks") as hooks:
            service.dispatch_antigravity("bak", **ask)
        self.assertIn("not.md", agy.start.call_args.args[0], "Eos has no listing tool")
        both = [str(self.project), str(self.files)]
        self.assertEqual(agy.start.call_args.kwargs["read_dirs"], both)
        self.assertEqual([str(r) for r in hooks.call_args.args[1]], both)
        for path, allowed in ((self.files / "a.dxf", True), (self.project / "not.md", True),
                              (self.base / "gizli.txt", False)):
            call = {"toolCall": {"name": "read_file", "args": {"Path": str(path)}}}
            self.assertEqual(project_read_tool_allowed(call, both), allowed, path)


class LargeSearchTests(Folders):
    def test_a_file_over_two_megabytes_is_searched(self):
        (self.project / "b.dxf").write_bytes(b"0\r\nLINE\r\n" * 400_000 + "8\r\nBORDÜR\r\n".encode("cp1254"))
        self.assertEqual(ProjectReader(self.project).search("bordür"), "b.dxf:800002: BORDÜR")

    def test_files_past_the_total_are_named_not_hidden(self):
        for name in ("a.txt", "b.txt"):
            (self.project / name).write_text("aranan", encoding="utf-8")
        with patch.object(reader_mod, "MAX_SEARCH_BYTES", 8):
            out = ProjectReader(self.project).search("aranan")
        self.assertIn("a.txt:1", out)
        self.assertIn("too large to search: b.txt", out)


if __name__ == "__main__":
    unittest.main()
