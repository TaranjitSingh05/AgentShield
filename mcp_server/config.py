"""MCP guard settings from environment variables only."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

# Align with agent.secure_read / backend.config MAX_UPLOAD_BYTES.
_DEFAULT_MAX_FILE_BYTES = 25 * 1024 * 1024
_DEFAULT_SCAN_TIMEOUT_SEC = 60.0

APPROVED_DIRS_ENV = "AGENTSHIELD_APPROVED_DIRS"
APPROVED_DIRS_SNAPSHOT_ENV = "AGENTSHIELD_APPROVED_DIRS_SNAPSHOT"
MAX_FILE_BYTES_ENV = "AGENTSHIELD_MAX_FILE_BYTES"
SCAN_TIMEOUT_ENV = "AGENTSHIELD_SCAN_TIMEOUT"
FLAG_REQUIRES_APPROVAL_ENV = "AGENTSHIELD_FLAG_REQUIRES_APPROVAL"
MAX_TOOL_RESULT_CHARS_ENV = "AGENTSHIELD_MCP_MAX_TOOL_RESULT_CHARS"
MAX_CONCURRENT_SCANS_ENV = "AGENTSHIELD_MCP_MAX_CONCURRENT_SCANS"
MAX_LIST_FILES_ENV = "AGENTSHIELD_MCP_MAX_LIST_FILES"
URL_FETCH_ENABLED_ENV = "AGENTSHIELD_MCP_URL_FETCH_ENABLED"
URL_FETCH_MAX_BYTES_ENV = "AGENTSHIELD_MCP_URL_FETCH_MAX_BYTES"
URL_FETCH_TIMEOUT_ENV = "AGENTSHIELD_MCP_URL_FETCH_TIMEOUT"
URL_FETCH_MAX_REDIRECTS_ENV = "AGENTSHIELD_MCP_URL_FETCH_MAX_REDIRECTS"

_DEFAULT_MAX_TOOL_RESULT_CHARS = 520_000
_DEFAULT_URL_FETCH_MAX_BYTES = 1_024 * 1024
_DEFAULT_URL_FETCH_TIMEOUT_SEC = 20.0
_DEFAULT_URL_FETCH_MAX_REDIRECTS = 3
_DEFAULT_MAX_CONCURRENT_SCANS = 4
_DEFAULT_MAX_LIST_FILES = 10_000

_TRUTHY = frozenset({"1", "true", "yes", "on"})


@dataclass(frozen=True)
class McpGuardSettings:
    """Runtime settings for the MCP guard. No secrets are stored or logged here."""

    approved_dir_strings: tuple[str, ...]
    max_file_bytes: int
    scan_timeout_sec: float
    flag_requires_approval: bool
    max_tool_result_chars: int
    max_concurrent_scans: int
    max_list_files: int
    url_fetch_enabled: bool
    url_fetch_max_bytes: int
    url_fetch_timeout_sec: float
    url_fetch_max_redirects: int

    @property
    def refuse_flagged_by_default(self) -> bool:
        return not self.flag_requires_approval


def _parse_positive_int(raw: str | None, default: int) -> int:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = int(str(raw).strip(), 10)
    except ValueError:
        return default
    return value if value > 0 else default


def _parse_positive_float(raw: str | None, default: float) -> float:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = float(str(raw).strip())
    except ValueError:
        return default
    return value if value > 0 else default


def _parse_flag_requires_approval(raw: str | None) -> bool:
    if raw is None:
        return False
    return str(raw).strip().lower() in _TRUTHY


def _parse_truthy(raw: str | None, *, default: bool = False) -> bool:
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in _TRUTHY


def _parse_approved_dirs(raw: str | None) -> tuple[str, ...]:
    if raw is None or not str(raw).strip():
        return ()
    parts = [piece.strip() for piece in raw.split(os.pathsep)]
    return tuple(piece for piece in parts if piece)


def _approved_dirs_from_snapshot(environ: Mapping[str, str]) -> tuple[str, ...] | None:
    from pathlib import Path

    from agentshield_paths import approved_dirs_snapshot_path
    from control_integrity import read_signed_envelope

    raw = environ.get(APPROVED_DIRS_SNAPSHOT_ENV)
    if raw is not None and str(raw).strip():
        path = Path(str(raw).strip())
    else:
        path = approved_dirs_snapshot_path(environ)
        if not path.is_file():
            return None
    payload, err = read_signed_envelope(path, environ=environ)
    if payload is None:
        return ()
    entries = payload.get("approvedDirs")
    if not isinstance(entries, list):
        return ()
    dirs = [str(piece).strip() for piece in entries if str(piece).strip()]
    return tuple(dirs)


def load_settings(environ: Mapping[str, str] | None = None) -> McpGuardSettings:
    """Read settings from ``environ`` (defaults to ``os.environ``)."""

    env = os.environ if environ is None else environ
    snapshot_dirs = _approved_dirs_from_snapshot(env)
    if snapshot_dirs is not None:
        approved = snapshot_dirs
    else:
        approved = _parse_approved_dirs(env.get(APPROVED_DIRS_ENV))
    return McpGuardSettings(
        approved_dir_strings=approved,
        max_file_bytes=_parse_positive_int(env.get(MAX_FILE_BYTES_ENV), _DEFAULT_MAX_FILE_BYTES),
        scan_timeout_sec=_parse_positive_float(env.get(SCAN_TIMEOUT_ENV), _DEFAULT_SCAN_TIMEOUT_SEC),
        flag_requires_approval=_parse_flag_requires_approval(env.get(FLAG_REQUIRES_APPROVAL_ENV)),
        max_tool_result_chars=_parse_positive_int(
            env.get(MAX_TOOL_RESULT_CHARS_ENV),
            _DEFAULT_MAX_TOOL_RESULT_CHARS,
        ),
        max_concurrent_scans=_parse_positive_int(
            env.get(MAX_CONCURRENT_SCANS_ENV),
            _DEFAULT_MAX_CONCURRENT_SCANS,
        ),
        max_list_files=_parse_positive_int(
            env.get(MAX_LIST_FILES_ENV),
            _DEFAULT_MAX_LIST_FILES,
        ),
        url_fetch_enabled=_parse_truthy(env.get(URL_FETCH_ENABLED_ENV), default=False),
        url_fetch_max_bytes=_parse_positive_int(
            env.get(URL_FETCH_MAX_BYTES_ENV),
            _DEFAULT_URL_FETCH_MAX_BYTES,
        ),
        url_fetch_timeout_sec=_parse_positive_float(
            env.get(URL_FETCH_TIMEOUT_ENV),
            _DEFAULT_URL_FETCH_TIMEOUT_SEC,
        ),
        url_fetch_max_redirects=_parse_positive_int(
            env.get(URL_FETCH_MAX_REDIRECTS_ENV),
            _DEFAULT_URL_FETCH_MAX_REDIRECTS,
        ),
    )