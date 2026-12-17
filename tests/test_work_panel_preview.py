"""Dilim B regression tests (30 Nov 2026): work panel races, error cleanup, # URLs, iframe clear, ZIP preview."""
from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

from core.agent_chat import AgentChatService
from core.local_preview import PreviewError, PreviewServers


class WorkPanelPreviewBackendTests(unittest.TestCase):
    def test_b4_preview_server_serves_hash_filename_from_panel_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "bölüm#1.html"
            target.write_text("<h1>Merhaba #1</h1>", encoding="utf-8")
            servers = PreviewServers()
            try:
                from urllib.parse import quote
                url = servers.url_for(root) + quote("bölüm#1.html", safe="/")
                with urllib.request.urlopen(url, timeout=3) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("Merhaba #1", resp.read().decode("utf-8"))
            finally:
                servers.stop_all()

    def test_b6_backend_lists_extracted_zip_entries_reads_text_and_blocks_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            from core.attachments import AttachmentStore
            chat = AgentChatService(MagicMock(), root / "chats.json")
            chat.attachments = AttachmentStore(root / "attachments")
            self.addCleanup(chat._diagnostics.close)
            conv = chat.store.create("zip-test", space="work")
            cid = conv["id"]
            zip_path = root / "ornek.zip"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("notlar.txt", "Merhaba zip")
                zf.writestr("alt/kod.py", "print(1)\n")
                zf.writestr(".env", "SECRET=123\n")
            batch_res = chat.attachments.add_path(cid, zip_path)
            batch_id = batch_res["batch"]
            chat.store.append_message(cid, "user", "incele", sender="user", metadata={"attachments": batch_res["items"], "attachment_batch": batch_id})

            files = chat.panel_files(cid)
            zip_att = next(a for a in files["attachments"] if a["path"].endswith("/"))
            listing = chat.panel_read(cid, "attachment", zip_att["path"], batch_id)
            self.assertEqual(listing["kind"], "archive")
            paths = [e["path"] for e in listing["entries"]]
            self.assertTrue(any(p.endswith("notlar.txt") for p in paths))
            self.assertTrue(any(p.endswith("alt/kod.py") for p in paths))
            self.assertFalse(any(".env" in p for p in paths))

            note_entry = next(p for p in paths if p.endswith("notlar.txt"))
            read_note = chat.panel_read(cid, "attachment", note_entry, batch_id)
            self.assertEqual(read_note["kind"], "text")
            self.assertEqual(read_note["text"], "Merhaba zip")

            with self.assertRaises((PermissionError, PreviewError)):
                chat.panel_read(cid, "attachment", zip_att["path"] + "../ornek.zip", batch_id)
            with self.assertRaises((PermissionError, PreviewError)):
                chat.panel_read(cid, "attachment", zip_att["path"] + ".env", batch_id)


if __name__ == "__main__":
    unittest.main()
