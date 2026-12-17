"""Dilim A regression tests (30 Nov 2026): onboarding wizard agent selection and error handling."""
from __future__ import annotations

import json
import subprocess
import unittest





class SetupWizardTests(unittest.TestCase):




    def test_a3_backend_forget_choice_raises_on_save_failure(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import core.auto_setup as auto_setup

        with tempfile.TemporaryDirectory() as tmp:
            state_file = Path(tmp) / "auto_setup.json"
            svc = auto_setup.AutoSetup(installer=None, state_path=state_file, resolve=lambda _t: "ok")
            svc._save({"consent": {"at": 1}})
            self.assertTrue(svc.consented())
            with patch.object(auto_setup, "atomic_write_json", side_effect=OSError("Disk salt okunur")):
                with self.assertRaises(OSError):
                    svc.forget_choice()
            # Old consent is still on disk because the write failed.
            self.assertTrue(svc.consented())



if __name__ == "__main__":
    unittest.main()
