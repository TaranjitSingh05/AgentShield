"""Path checks for MCP file tools (multi-root, fail closed)."""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

_FILE_ATTRIBUTE_REPARSE_POINT = 0x400

_RESERVED_DEVICE_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        "COM0",
        "COM1",
        "COM2",
        "COM3",
        "COM4",
        "COM5",
        "COM6",
        "COM7",
        "COM8",
        "COM9",
        "LPT0",
        "LPT1",
        "LPT2",
        "LPT3",
        "LPT4",
        "LPT5",
        "LPT6",
        "LPT7",
        "LPT8",
        "LPT9",
    }
)

_EXTENDED_UNC_PREFIX = re.compile(r"^\\\\[?]\\UNC\\", re.IGNORECASE)


@dataclass(frozen=True)
class ApprovedPath:
    """A regular file path that passed policy checks (symlink not followed)."""

    path: Path


@dataclass(frozen=True)
class PathRefusal:
    """Why a path was rejected. Must not describe locations outside approved folders."""

    reason: str


def check_requested_path(
    path: str | Path,
    *,
    approved_dirs: Sequence[str | Path],
) -> ApprovedPath | PathRefusal:
    """Validate ``path`` against one or more approved directory roots.

    Does not follow symlinks or junctions while traversing. Returns ``PathRefusal``
    for any policy violation, including missing files and paths outside all roots.
    """

    raw_text = str(path)
    if "\x00" in raw_text:
        return PathRefusal("null byte in path")
    if _is_unc_path(raw_text):
        return PathRefusal("UNC paths are not permitted")
    if _has_verbatim_win32_path(raw_text):
        return PathRefusal("verbatim Win32 paths are not permitted")
    if _has_alternate_data_stream(raw_text):
        return PathRefusal("alternate data streams are not permitted")
    if _path_contains_reserved_device_name(raw_text):
        return PathRefusal("reserved device name in path")

    roots = _resolve_approved_roots(approved_dirs)
    if not roots:
        return PathRefusal("no approved folders are configured")

    raw = Path(raw_text)
    if any(part == ".." for part in raw.parts):
        return PathRefusal("parent directory segment is not permitted")

    saw_not_found = False
    for root in roots:
        outcome = _resolve_under_root(raw, root)
        if isinstance(outcome, ApprovedPath):
            return outcome
        if outcome.reason == "not found":
            saw_not_found = True
            continue
        if outcome.reason == "path is not permitted":
            continue
        return outcome

    if saw_not_found:
        return PathRefusal("file not found")
    return PathRefusal("path is not permitted")


def _resolve_approved_roots(approved_dirs: Sequence[str | Path]) -> list[Path]:
    roots: list[Path] = []
    for entry in approved_dirs:
        if entry is None or str(entry).strip() == "":
            continue
        root = Path(str(entry))
        if _is_reparse(root):
            continue
        try:
            resolved = root.resolve(strict=True)
        except OSError:
            continue
        if resolved.is_dir() and not _is_reparse(resolved):
            roots.append(resolved)
    return roots


def _resolve_under_root(raw: Path, root: Path) -> ApprovedPath | PathRefusal:
    candidate = raw if raw.is_absolute() else root / raw
    if any(part == ".." for part in candidate.parts):
        return PathRefusal("parent directory segment is not permitted")

    relative = _relative_to_root(candidate, root)
    if relative is None:
        return PathRefusal("path is not permitted")

    if not relative.parts:
        return PathRefusal("path is not a file")

    current = root
    for part in relative.parts:
        if part in (".", ".."):
            return PathRefusal("parent directory segment is not permitted")
        if _is_reserved_device_component(part):
            return PathRefusal("reserved device name in path")
        current = current / part
        if _is_reparse(current):
            return PathRefusal("symbolic link or junction in path")
        if not current.exists():
            return PathRefusal("not found")
        if _is_reparse(current):
            return PathRefusal("symbolic link or junction in path")

    if not current.is_file():
        return PathRefusal("path is not a file")

    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError):
        return PathRefusal("path is not permitted")

    if _is_reparse(current):
        return PathRefusal("symbolic link or junction in path")
    return ApprovedPath(current)


def _relative_to_root(candidate: Path, root: Path) -> Path | None:
    """Path from ``root`` to ``candidate`` when ``candidate`` is under ``root``."""

    root_abs = _normalize_path_name(root.resolve(strict=True))
    cand_abs = candidate if candidate.is_absolute() else root_abs / candidate
    cand_abs = _normalize_path_name(cand_abs)
    try:
        return cand_abs.relative_to(root_abs)
    except ValueError:
        return None


def _normalize_path_name(path: Path) -> Path:
    if os.name != "nt":
        return path.resolve(strict=False)
    import ctypes

    kernel32 = ctypes.windll.kernel32
    buffer = ctypes.create_unicode_buffer(32768)
    written = kernel32.GetLongPathNameW(str(path), buffer, len(buffer))
    if written == 0 or written >= len(buffer):
        return path.resolve(strict=False)
    return Path(buffer.value)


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


def _has_verbatim_win32_path(path_str: str) -> bool:
    if os.name != "nt":
        return False
    normalized = path_str.replace("/", "\\")
    lower = normalized.lower()
    return lower.startswith("\\\\?\\") or lower.startswith("\\\\.\\")


def _is_unc_path(path_str: str) -> bool:
    normalized = path_str.replace("/", "\\")
    if _EXTENDED_UNC_PREFIX.match(normalized):
        return True
    lower = normalized.lower()
    if lower.startswith("\\\\?\\unc\\"):
        return True
    if lower.startswith("\\\\?\\") or lower.startswith("\\\\.\\"):
        return False
    return normalized.startswith("\\\\")


def _has_alternate_data_stream(path_str: str) -> bool:
    if os.name != "nt":
        return False
    normalized = path_str.replace("/", "\\")
    if normalized.startswith("\\\\?\\"):
        normalized = normalized[4:]
    if len(normalized) >= 2 and normalized[1] == ":":
        return ":" in normalized[2:]
    return ":" in normalized


def _path_contains_reserved_device_name(path_str: str) -> bool:
    for part in Path(path_str).parts:
        if _is_reserved_device_component(part):
            return True
    return False


def _is_reserved_device_component(part: str) -> bool:
    stem = part.split(".")[0].upper()
    return stem in _RESERVED_DEVICE_NAMES