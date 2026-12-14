"""macOS's own /var, /tmp and /etc links into /private pass link-free path checks; nothing else does."""
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from core.path_identity import is_system_alias


def _info(mode=stat.S_IFLNK | 0o755, uid=0):
    return os.stat_result((mode, 0, 0, 1, uid, 0, 0, 0, 0, 0))


class SystemAliasTests(unittest.TestCase):
    def check(self, path="/var", *, platform="darwin", info=None, link="private/var"):
        return is_system_alias(path, platform=platform, lstat=lambda _p: info or _info(),
                               readlink=lambda _p: link)

    def test_macos_root_owned_private_links_are_aliases(self):
        self.assertTrue(self.check("/var"))
        self.assertTrue(self.check(Path("/tmp"), link="private/tmp"))
        self.assertTrue(self.check("/etc", link="/private/etc"))

    def test_other_platforms_have_no_aliases(self):
        self.assertFalse(self.check(platform="win32"))
        self.assertFalse(self.check(platform="linux"))

    def test_any_other_link_is_still_a_link(self):
        self.assertFalse(self.check("/Users"))
        self.assertFalse(self.check("/var/folders"))
        self.assertFalse(self.check("/private/var"))
        self.assertFalse(self.check(info=_info(uid=501)))              # not owned by root
        self.assertFalse(self.check(link="Users/attacker/var"))       # points elsewhere
        self.assertFalse(self.check(info=_info(mode=stat.S_IFDIR | 0o755)))  # a real folder

    def test_unreadable_alias_is_not_trusted(self):
        def fail(_p):
            raise OSError("gone")
        self.assertFalse(is_system_alias("/var", platform="darwin", lstat=fail, readlink=fail))

    def test_user_link_under_a_temp_folder_is_still_refused(self):
        from core.free_chat_codex import _ancestors_problem
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real"
            real.mkdir()
            link = Path(tmp) / "var"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with patch("core.path_identity.sys.platform", "darwin"):
                self.assertIn("bağlantı", _ancestors_problem(link / "x", "taban klasör"))


if __name__ == "__main__":
    unittest.main()
