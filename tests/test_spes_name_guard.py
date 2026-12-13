"""Uygulamanın adı SpeS: eski "Quartz" adı yalnız bilinen, gerekçeli yerlerde kalabilir."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Eski adla duran kullanıcı verisini tanımak/taşımak ya da korumak için eski adı bilmek zorunda olanlar.
LEGACY_AWARE = {
    "core/app_paths.py", "tests/test_app_paths.py", "tests/test_spes_name_guard.py",
    "core/conversation_store.py", "spes_entry.py", "mobile_server.py", "core/low_spec_optimizer.py",
    ".gitignore", "scripts/audit_publish.py", "installer/SpeS.iss",
    "config.py", "core/launch_interact.py", "tests/test_launch_interact.py", "core/workspace_checkpoint.py",
    "tests/test_security_hardening.py",
}
DATED = re.compile(r"_20\d{6}")
# Gerçek dış adlar: GitHub deposu, diskteki eski çalışma/yedek klasörleri, sınav fikstürleri.
ALLOWED_LINE = re.compile(r"sdfallen/Quartz|\.codex[\\/]|\.gemini[\\/]|quartzexam|"
                          r"docs/QUARTZ_\w+\.md|(?:^|[^\w])QUARTZ_[A-Z_]+_20\d{6}", re.I)


def historical(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return path.startswith("docs/") and (name.upper().startswith(("QUARTZ_", "CODEX_")) or bool(DATED.search(name)))


class SpeSNameGuardTests(unittest.TestCase):
    def test_legacy_name_only_where_it_is_needed(self):
        try:
            listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git çalışma ağacı değil")
        offenders = []
        for path in filter(None, listed.stdout.decode("utf-8").split("\0")):
            if path in LEGACY_AWARE or historical(path):
                continue
            if "quartz" in path.lower():
                offenders.append(f"{path} (dosya adı)")
                continue
            file = ROOT / path
            try:
                text = file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if "quartz" in line.lower() and not ALLOWED_LINE.search(line):
                    offenders.append(f"{path}:{number}: {line.strip()[:120]}")
        self.assertEqual(offenders, [], "Eski 'Quartz' adı beklenmeyen yerde:\n" + "\n".join(offenders[:40]))


if __name__ == "__main__":
    unittest.main()
