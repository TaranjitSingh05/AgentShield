from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

_SKIP_NAME_PREFIXES = ("~$",)
_SKIP_NAME_SUFFIXES = (
    ".tmp",
    ".temp",
    ".crdownload",
    ".part",
    ".partial",
    ".download",
)


@dataclass(frozen=True)
class WalkLimits:
    allowed_suffixes: frozenset[str]
    max_depth: int
    max_files: int
    skip_dir_names: frozenset[str]


@dataclass(frozen=True)
class WalkResult:
    paths: tuple[Path, ...]
    truncated: bool
    cursor: str | None


def is_temporary_name(name: str) -> bool:
    lower = name.lower()
    if any(name.startswith(prefix) for prefix in _SKIP_NAME_PREFIXES):
        return True
    return any(lower.endswith(suffix) for suffix in _SKIP_NAME_SUFFIXES)


def iter_supported_files(
    roots: Sequence[Path],
    *,
    limits: WalkLimits,
    skip_roots: Iterable[Path] = (),
    start_after: str | None = None,
) -> WalkResult:
    """List supported files under ``roots`` without reading file contents.

    Walk is sorted and bounded. ``start_after`` (resolved path string) resumes
    after a previous truncated walk so large folders are visited over ticks.
    """

    skip_resolved = _resolved_dirs(skip_roots)
    found: list[Path] = []
    truncated = False
    last_seen: str | None = None
    passed_cursor = start_after is None
    budget = max(1, limits.max_files)

    for root in roots:
        try:
            root_resolved = root.resolve()
        except OSError:
            continue
        if not root_resolved.is_dir():
            continue
        if _is_skipped_dir(root_resolved, skip_resolved):
            continue
        for path in _walk_one(root_resolved, limits=limits, skip_resolved=skip_resolved):
            key = str(path)
            last_seen = key
            if not passed_cursor:
                if key <= start_after:
                    continue
                passed_cursor = True
            found.append(path)
            if len(found) >= budget:
                truncated = True
                return WalkResult(paths=tuple(found), truncated=True, cursor=key)
    return WalkResult(paths=tuple(found), truncated=truncated, cursor=last_seen if truncated else None)


def _walk_one(root: Path, *, limits: WalkLimits, skip_resolved: list[Path]) -> list[Path]:
    collected: list[Path] = []
    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack:
        current, depth = stack.pop()
        if depth > limits.max_depth:
            continue
        try:
            entries = sorted(current.iterdir(), key=lambda item: item.name.lower())
        except OSError:
            continue
        dirs: list[Path] = []
        for entry in entries:
            try:
                if entry.is_symlink():
                    continue
            except OSError:
                continue
            if entry.is_dir():
                name = entry.name
                if name in limits.skip_dir_names or name.startswith("."):
                    continue
                if _is_skipped_dir(entry, skip_resolved):
                    continue
                dirs.append(entry)
                continue
            if not entry.is_file():
                continue
            if is_temporary_name(entry.name):
                continue
            suffix = entry.suffix.lower()
            if suffix not in limits.allowed_suffixes:
                continue
            try:
                collected.append(entry.resolve())
            except OSError:
                collected.append(entry)
        for child in reversed(dirs):
            stack.append((child, depth + 1))
    collected.sort(key=lambda item: str(item).lower())
    return collected


def _resolved_dirs(paths: Iterable[Path]) -> list[Path]:
    resolved: list[Path] = []
    for path in paths:
        try:
            item = path.resolve()
        except OSError:
            continue
        resolved.append(item)
    return resolved


def _is_skipped_dir(path: Path, skip_resolved: list[Path]) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        return False
    for skipped in skip_resolved:
        try:
            resolved.relative_to(skipped)
            return True
        except ValueError:
            continue
    return False
