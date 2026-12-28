from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FileFingerprint:
    size: int
    mtime_ns: int


def snapshot_file(path: Path) -> FileFingerprint | None:
    """Return size and mtime for a regular file, or None if it cannot be statted."""

    try:
        info = path.stat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return FileFingerprint(size=int(info.st_size), mtime_ns=int(info.st_mtime_ns))


def fingerprints_match(left: FileFingerprint | None, right: FileFingerprint | None) -> bool:
    if left is None or right is None:
        return False
    return left.size == right.size and left.mtime_ns == right.mtime_ns
