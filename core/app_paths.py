"""SpeS veri yerleri ve eski "Quartz" adından tek seferlik taşıma (5 Ara 2026).

Uygulamanın eski adı Quartz'dı; veriler şu yerlerde o adla duruyor olabilir:

- ``%LOCALAPPDATA%\\Quartz``            → ``%LOCALAPPDATA%\\SpeS``
- ``~/.quartz``                         → ``~/.spes``
- program klasöründeki ``quartz_*.json`` / ``quartz_*.log``, ``quartz_deleted_chats``
  ve ``.quartz``                        → ``spes_*`` / ``.spes``

``migrate_legacy`` uygulama hiçbir veri dosyasını açmadan önce, giriş noktasında bir kez
çalışır. Kurallar: yalnız yeni ad yoksa taşınır (yeni ad varsa eski olduğu gibi kalır,
birleştirme yapılmaz); taşıma aynı birimde yeniden adlandırmadır, kopya/silme yoktur;
bir adım başarısız olursa o ana kadar yapılanlar geri alınır ve ``MigrationError``
yükselir (eski veriler eski adlarıyla eksiksiz kalır, uygulama boş veriyle açılmaz).
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "SpeS"
LEGACY_NAME = "Quartz"
DOT_DIR = ".spes"
LEGACY_DOT_DIR = ".quartz"
PREFIX = "spes_"
LEGACY_PREFIX = "quartz_"
_SIDE_SUFFIXES = (".json", ".log")
_SIDE_DIRS = {"quartz_deleted_chats"}


class MigrationError(RuntimeError):
    pass


def _local_root() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))


def local_home() -> Path:
    """%LOCALAPPDATA%\\SpeS (oluşturmaz)."""
    return _local_root() / APP_NAME


def user_dot_dir() -> Path:
    """~/.spes (oluşturmaz)."""
    return Path.home() / DOT_DIR


def _side_moves(base_dir: Path) -> list[tuple[Path, Path]]:
    moves = []
    try:
        entries = sorted(base_dir.iterdir())
    except OSError:
        return moves
    for old in entries:
        name = old.name
        if name == LEGACY_DOT_DIR and old.is_dir():
            moves.append((old, base_dir / DOT_DIR))
        elif name.startswith(LEGACY_PREFIX) and (
                (old.is_dir() and name in _SIDE_DIRS)
                or (old.is_file() and name.endswith(_SIDE_SUFFIXES))):
            moves.append((old, base_dir / (PREFIX + name[len(LEGACY_PREFIX):])))
    return moves


def plan_migration(base_dir) -> list[tuple[Path, Path]]:
    """Yapılacak (eski, yeni) yeniden adlandırmalar; yeni adı zaten olanlar atlanır."""
    candidates = [(_local_root() / LEGACY_NAME, local_home()),
                  (Path.home() / LEGACY_DOT_DIR, user_dot_dir())]
    candidates += _side_moves(Path(base_dir))
    return [(old, new) for old, new in candidates if old.exists() and not new.exists()]


def migrate_legacy(base_dir, rename=os.rename) -> list[tuple[Path, Path]]:
    """Eski adlı verileri yeni adlara taşır; hepsi ya olur ya hiçbiri (geri alma ile)."""
    done = []
    for old, new in plan_migration(base_dir):
        try:
            rename(old, new)
        except OSError as exc:
            for moved_old, moved_new in reversed(done):
                try:
                    rename(moved_new, moved_old)
                except OSError:
                    pass
            raise MigrationError(
                f"Eski SpeS verisi taşınamadı: {old} ({exc.strerror or exc}). "
                "SpeS'in eski sürümü ya da onu kullanan bir program açık olabilir; kapatıp yeniden deneyin. "
                "Verileriniz eski yerinde, olduğu gibi duruyor.") from exc
        done.append((old, new))
    return done


LEGACY_SENDER = "quartz"
SENDER = "spes"


def normalize_sender(value):
    """Eski sohbet kayıtlarındaki "quartz" gönderen/alıcı kimliğini yeni ada çevirir."""
    return SENDER if value == LEGACY_SENDER else value
