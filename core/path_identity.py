"""Stable filesystem identities across Windows path aliases.

Windows can expose the same directory through a long path and an 8.3 short
path (for example ``runneradmin`` and ``RUNNER~1``).  Security and ownership
checks must compare the resolved identity, not the spelling supplied by a
caller.
"""
import os
import stat
import sys
from pathlib import Path

# macOS keeps /var, /tmp and /etc as root-owned links into /private (protected by SIP).
# Every temporary folder (/var/folders/...) passes through one of them, so link-free
# path checks must not count these three; any other link still fails them.
_MACOS_SYSTEM_ALIASES = {"/var": "private/var", "/tmp": "private/tmp", "/etc": "private/etc"}


def is_system_alias(value, *, platform=None, lstat=os.lstat, readlink=os.readlink) -> bool:
    """True only for macOS's own /var, /tmp or /etc link into /private, owned by root."""
    if (platform or sys.platform) != "darwin":
        return False
    text = os.fspath(value)
    target = _MACOS_SYSTEM_ALIASES.get(text)
    if target is None:
        return False
    try:
        info = lstat(text)
        link = readlink(text)
    except OSError:
        return False
    return stat.S_ISLNK(info.st_mode) and info.st_uid == 0 and link in (target, "/" + target)


def canonical_path(value, *, strict=False):
    return Path(value).expanduser().resolve(strict=strict)


def canonical_key(value, *, strict=False):
    return os.path.normcase(str(canonical_path(value, strict=strict)))


def canonical_relative(child, root):
    return canonical_path(child, strict=True).relative_to(
        canonical_path(root, strict=True)
    )
