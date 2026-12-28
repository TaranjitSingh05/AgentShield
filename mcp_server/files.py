"""Bounded reads of regular files (fail closed, no symlink follow)."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path

ALLOWED_SUFFIXES = frozenset({".txt", ".text", ".pdf", ".docx", ".html", ".htm"})
MAX_TEXT_CHARS = 500_000

_FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class FileReadRefusal(Exception):
    """Why file bytes were not returned."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class FileSnapshot:
    path: Path
    data: bytes


def read_regular_file(path: Path, *, max_bytes: int) -> FileSnapshot:
    """Read a regular file once without following a symlink or junction."""

    if _is_reparse(path):
        raise FileReadRefusal("symbolic link or junction in path")
    try:
        before = path.lstat()
    except OSError as exc:
        raise FileReadRefusal("file not readable") from exc
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
        raise FileReadRefusal("not a regular file")
    if before.st_size > max_bytes:
        raise FileReadRefusal("file too large")

    flags = os.O_RDONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise FileReadRefusal("could not open file") from exc
    try:
        after = os.fstat(fd)
        if not stat.S_ISREG(after.st_mode):
            raise FileReadRefusal("not a regular file")
        if hasattr(os.path, "samestat") and not os.path.samestat(before, after):
            raise FileReadRefusal("file identity changed while opening")
        chunks: list[bytes] = []
        total = 0
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > max_bytes:
                raise FileReadRefusal("file too large")
            chunks.append(block)
        return FileSnapshot(path=path, data=b"".join(chunks))
    finally:
        os.close(fd)


def suffix_supported(path: Path) -> bool:
    return path.suffix.lower() in ALLOWED_SUFFIXES


def _is_reparse(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    attributes = getattr(info, "st_file_attributes", 0) or 0
    return bool(attributes & _FILE_ATTRIBUTE_REPARSE_POINT)