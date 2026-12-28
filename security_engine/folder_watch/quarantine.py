from __future__ import annotations

import re
import shutil
from pathlib import Path
from uuid import uuid4

_UNSAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(name: str, *, fallback: str = "document") -> str:
    trimmed = Path(name).name.strip() or fallback
    cleaned = _UNSAFE_NAME.sub("_", trimmed).strip("._") or fallback
    return cleaned[:180]


def move_to_quarantine(source: Path, *, quarantine_root: Path, item_id: str) -> Path:
    """Move ``source`` into quarantine. Never unlinks without a destination."""

    if not source.is_file():
        raise FileNotFoundError("source is not a file")
    dest_dir = quarantine_root / item_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / safe_filename(source.name)
    if dest.exists():
        dest = dest_dir / f"{dest.stem}-{uuid4().hex[:8]}{dest.suffix}"
    shutil.move(str(source), str(dest))
    if source.exists():
        raise OSError("quarantine move did not relocate the source file")
    if not dest.is_file():
        raise OSError("quarantine destination is missing after move")
    return dest


def restore_from_quarantine(stored: Path, original: Path) -> Path:
    """Move a quarantined file back. Never overwrites an existing original."""

    if not stored.is_file():
        raise FileNotFoundError("quarantined file is missing")
    dest = original
    if dest.exists():
        dest = original.with_name(f"{original.stem}-restored-{uuid4().hex[:8]}{original.suffix}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(stored), str(dest))
    if stored.exists():
        raise OSError("restore move did not relocate the quarantined file")
    if not dest.is_file():
        raise OSError("restored file is missing after move")
    return dest
