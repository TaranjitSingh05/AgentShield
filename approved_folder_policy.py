"""Rules for which folders may be approved and which files the guard must not read."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

APPROVED_FOLDER_HINT = (
    "Create a dedicated folder for documents your assistant may read "
    "(for example Documents\\AgentShield\\approved) and choose that folder instead."
)

_REPO_MARKERS: tuple[str, ...] = (
    ".git",
    ".svn",
    ".hg",
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "pyproject.toml",
    "setup.py",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "composer.json",
    "Gemfile",
    "build.gradle",
    "build.gradle.kts",
)

_BROWSER_PROFILE_DIR_NAMES = frozenset(
    {
        "user data",
        "mozilla",
        "firefox",
        "bravesoftware",
        "microsoft edge",
        "opera software",
        "google",
        "chromium",
    }
)

_PASSWORD_STORE_FILE_NAMES = frozenset(
    {
        "login data",
        "logins.json",
        "key3.db",
        "key4.db",
        "cert9.db",
        "signons.sqlite",
        "cookies",
        "web data",
        "local state",
    }
)


@dataclass(frozen=True)
class FolderApprovalAssessment:
    ok: bool
    reason: str
    message: str


def _normalized(p: Path) -> Path:
    try:
        return p.expanduser().resolve(strict=False)
    except OSError:
        return p.expanduser()


def _user_home() -> Path:
    return Path.home().resolve(strict=False)


def is_drive_root(path: Path) -> bool:
    resolved = _normalized(path)
    if os.name == "nt":
        drive = resolved.drive
        if not drive:
            return False
        root = Path(f"{drive}\\")
        try:
            return resolved == root.resolve(strict=False)
        except OSError:
            return str(resolved).rstrip("\\/") == drive.rstrip("\\/")
    return resolved == Path("/")


def is_user_home_directory(path: Path) -> bool:
    resolved = _normalized(path)
    home = _user_home()
    return resolved == home


def has_project_or_repo_marker(path: Path) -> bool:
    resolved = _normalized(path)
    if not resolved.is_dir():
        return False
    for marker in _REPO_MARKERS:
        if (resolved / marker).exists():
            return True
    return False


def _name_matches_secret_pattern(name: str) -> bool:
    lowered = name.lower()
    if lowered == ".env" or lowered.startswith(".env."):
        return True
    patterns = (
        "*.pem",
        "*.key",
        "id_rsa*",
        "credentials*",
        "*.pfx",
        "*.kdbx",
    )
    return any(fnmatch.fnmatch(lowered, pattern) for pattern in patterns)


def is_secret_like_name(name: str) -> bool:
    """True for secret filenames or well-known password-store names."""

    lowered = name.lower().strip()
    if lowered == ".git":
        return True
    if lowered in _PASSWORD_STORE_FILE_NAMES:
        return True
    return _name_matches_secret_pattern(name)


def is_secret_like_path(path: str | Path) -> bool:
    """True when ``path`` names a file or directory segment we must not read."""

    parts = Path(str(path)).parts
    for part in parts:
        if is_secret_like_name(part):
            return True
        if part.lower() in _BROWSER_PROFILE_DIR_NAMES:
            return True
    return False


def folder_contains_secret_like_entries(
    root: Path,
    *,
    max_entries: int = 4000,
) -> bool:
    """Shallow scan for secret-like names under ``root`` (bounded work)."""

    resolved = _normalized(root)
    if not resolved.is_dir():
        return False
    seen = 0
    for dirpath, dirnames, filenames in os.walk(resolved, topdown=True, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = [d for d in dirnames if d not in (".", "..")]
        for name in list(dirnames) + list(filenames):
            seen += 1
            if seen > max_entries:
                return True
            if is_secret_like_name(name):
                return True
            if name.lower() in _BROWSER_PROFILE_DIR_NAMES:
                return True
        if seen > max_entries:
            break
    return False


def assess_folder_for_approval(path: str | Path) -> FolderApprovalAssessment:
    resolved = _normalized(Path(str(path)))
    if not resolved.exists():
        return FolderApprovalAssessment(
            ok=False,
            reason="folder not found",
            message=f"That folder was not found. {APPROVED_FOLDER_HINT}",
        )
    if not resolved.is_dir():
        return FolderApprovalAssessment(
            ok=False,
            reason="not a folder",
            message=f"That path is not a folder. {APPROVED_FOLDER_HINT}",
        )
    if is_drive_root(resolved):
        return FolderApprovalAssessment(
            ok=False,
            reason="drive root not allowed",
            message=(
                "Entire drives cannot be approved. "
                f"{APPROVED_FOLDER_HINT}"
            ),
        )
    if is_user_home_directory(resolved):
        return FolderApprovalAssessment(
            ok=False,
            reason="home folder not allowed",
            message=(
                "Your whole user profile folder cannot be approved. "
                f"{APPROVED_FOLDER_HINT}"
            ),
        )
    if has_project_or_repo_marker(resolved):
        return FolderApprovalAssessment(
            ok=False,
            reason="project or repo root not allowed",
            message=(
                "This folder looks like a code project or git repository root. "
                f"{APPROVED_FOLDER_HINT}"
            ),
        )
    if folder_contains_secret_like_entries(resolved):
        return FolderApprovalAssessment(
            ok=False,
            reason="secret-like files present",
            message=(
                "This folder already contains secret or credential files (such as .env, keys, or .git). "
                f"{APPROVED_FOLDER_HINT}"
            ),
        )
    return FolderApprovalAssessment(ok=True, reason="", message="")


def filter_approvable_folder_paths(paths: Iterable[str | Path]) -> tuple[list[str], list[str]]:
    """Return (accepted, rejection_messages)."""

    accepted: list[str] = []
    messages: list[str] = []
    for entry in paths:
        text = str(entry or "").strip()
        if not text:
            continue
        assessment = assess_folder_for_approval(text)
        if assessment.ok:
            accepted.append(str(_normalized(Path(text))))
        else:
            messages.append(assessment.message or assessment.reason)
    return accepted, messages


SECRET_FILE_READ_REASON = (
    "Secret, credential, or browser password-store files cannot be read through AgentShield."
)