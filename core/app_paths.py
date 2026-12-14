"""SpeS veri yerleri ve eski "Quartz" adından tek seferlik taşıma (13 Ara 2026).

Uygulamanın eski adı Quartz'dı; veriler şu yerlerde o adla duruyor olabilir:

- ``%LOCALAPPDATA%\\Quartz``            → ``%LOCALAPPDATA%\\SpeS``
- ``~/.quartz``                         → ``~/.spes``
- program klasöründeki ``quartz_*.json`` / ``quartz_*.log``, ``quartz_deleted_chats``
  ve ``.quartz``                        → ``spes_*`` / ``.spes``

``migrate_legacy`` uygulama hiçbir veri dosyasını açmadan önce, giriş noktasında bir kez
çalışır. Kurallar:

- Taşıma aynı birimde yeniden adlandırmadır; kopya ya da silme yoktur.
- Yeni adda bir dosya zaten varsa eski dosyaya dokunulmaz (birleştirme yapılmaz, yeni ad kazanır).
- Bir klasörün yeni adı zaten varsa (ör. ``%LOCALAPPDATA%\\SpeS`` önceki sürümlerde tanı ve onarım
  kayıtları için açılmıştı) eski klasörün içindekiler tek tek, yalnız yeni klasörde olmayanlar
  taşınır; ikisinde de olan bir alt klasörün içine aynı kuralla inilir. Taşıma bitince boş kalan
  eski klasörler kaldırılır; içinde bir dosya kaldıysa olduğu gibi durur.
- Bir adım başarısız olursa o ana kadar yapılanlar geri alınır ve ``MigrationError`` yükselir
  (eski veriler eski adlarıyla eksiksiz kalır, uygulama boş veriyle açılmaz).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "SpeS"
LEGACY_NAME = "Quartz"
DOT_DIR = ".spes"
LEGACY_DOT_DIR = ".quartz"
PREFIX = "spes_"
LEGACY_PREFIX = "quartz_"
ENV_PREFIX = "SPES_"
LEGACY_ENV_PREFIX = "QUARTZ_"
_SIDE_SUFFIXES = (".json", ".log")
_SIDE_DIRS = {"quartz_deleted_chats"}


class MigrationError(RuntimeError):
    pass


def local_root(platform=None) -> Path:
    """Kullanıcının uygulama verisi kökü (oluşturmaz).

    Windows: ``%LOCALAPPDATA%``. macOS: ``~/Library/Application Support`` (Apple'ın uygulama verisi
    yeri). ``LOCALAPPDATA`` ortam değişkeni verilmişse her sistemde o kazanır (testler ve elle
    yönlendirme için). SpeS'in her veri klasörü bunun altındaki ``SpeS`` klasöründen çözülür.
    """
    configured = os.environ.get("LOCALAPPDATA")
    if configured:
        return Path(configured)
    if (platform or sys.platform) == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path.home() / "AppData" / "Local"


_local_root = local_root


def local_home() -> Path:
    """SpeS'in veri klasörü: Windows'ta %LOCALAPPDATA%\\SpeS, Mac'te ~/Library/Application Support/SpeS (oluşturmaz)."""
    return local_root() / APP_NAME


def user_dot_dir() -> Path:
    """~/.spes (oluşturmaz)."""
    return Path.home() / DOT_DIR


def _is_real_dir(path: Path) -> bool:
    return path.is_dir() and not path.is_symlink()


def _side_moves(base_dir: Path) -> list[tuple[Path, Path]]:
    moves = []
    try:
        entries = sorted(base_dir.iterdir())
    except OSError:
        return moves
    for old in entries:
        name = old.name
        if old.is_symlink():
            continue
        if name == LEGACY_DOT_DIR and old.is_dir():
            moves.append((old, base_dir / DOT_DIR))
        elif name.startswith(LEGACY_PREFIX) and (
                (old.is_dir() and name in _SIDE_DIRS)
                or (old.is_file() and name.endswith(_SIDE_SUFFIXES))):
            moves.append((old, base_dir / (PREFIX + name[len(LEGACY_PREFIX):])))
    return moves


def _candidates(base_dir) -> list[tuple[Path, Path]]:
    candidates = [(_local_root() / LEGACY_NAME, local_home()),
                  (Path.home() / LEGACY_DOT_DIR, user_dot_dir())]
    candidates += _side_moves(Path(base_dir))
    return [(old, new) for old, new in candidates if os.path.lexists(old)]


def _merge_plan(old: Path, new: Path, moves: list, kept: list) -> None:
    """Fill ``moves`` with renames that bring ``old`` under ``new``; ``kept`` gets what stays."""
    if not os.path.lexists(new):
        moves.append((old, new))
        return
    if not (_is_real_dir(old) and _is_real_dir(new)):
        kept.append(old)  # the new name wins; the old one is left exactly as it is
        return
    try:
        children = sorted(old.iterdir())
    except OSError as exc:
        raise MigrationError(f"Eski SpeS verisi okunamadı: {old} ({exc.strerror or exc}). "
                             "Verileriniz eski yerinde, olduğu gibi duruyor.") from exc
    for child in children:
        _merge_plan(child, new / child.name, moves, kept)


def _plan(base_dir) -> tuple[list, list, list]:
    moves, kept, merged = [], [], []
    for old, new in _candidates(base_dir):
        if _is_real_dir(old) and _is_real_dir(new):
            merged.append(old)
        _merge_plan(old, new, moves, kept)
    return moves, kept, merged


def plan_migration(base_dir) -> list[tuple[Path, Path]]:
    """Yapılacak (eski, yeni) yeniden adlandırmalar; yeni adı zaten olanlar atlanır."""
    return _plan(base_dir)[0]


def leftovers(base_dir) -> list[Path]:
    """Yeni adı zaten dolu olduğu için eski adıyla kalacak olanlar (yalnız bilgi için)."""
    return _plan(base_dir)[1]


def migrate_legacy(base_dir, rename=os.rename) -> list[tuple[Path, Path]]:
    """Eski adlı verileri yeni adlara taşır; hepsi ya olur ya hiçbiri (geri alma ile)."""
    moves, _kept, merged = _plan(base_dir)
    done = []
    for old, new in moves:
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
    for root in merged:
        _remove_empty_folders(root)
    return done


def _remove_empty_folders(root: Path) -> None:
    """Remove ``root`` and the folders under it that are empty; a file is never removed."""
    for current, _dirs, _files in os.walk(root, topdown=False):
        try:
            os.rmdir(current)
        except OSError:
            pass  # not empty (something was kept) or in use: left as it is


def adopt_legacy_env(environ=None) -> list[str]:
    """``QUARTZ_*`` ayarları (.env ya da Windows ortamı) ``SPES_*`` adı boşsa onun yerine geçer."""
    environ = os.environ if environ is None else environ
    adopted = []
    for key in sorted(k for k in list(environ) if k.upper().startswith(LEGACY_ENV_PREFIX)):
        new_key = ENV_PREFIX + key[len(LEGACY_ENV_PREFIX):]
        if new_key not in environ:
            environ[new_key] = environ[key]
            adopted.append(new_key)
    return adopted


LEGACY_SENDER = "quartz"
SENDER = "spes"


def normalize_sender(value):
    """Eski sohbet kayıtlarındaki "quartz" gönderen/alıcı kimliğini yeni ada çevirir."""
    return SENDER if value == LEGACY_SENDER else value
