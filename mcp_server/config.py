"""MCP guard settings from environment variables only."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

# Align with agent.secure_read / backend.config MAX_UPLOAD_BYTES.
_DEFAULT_MAX_FILE_BYTES = 25 * 1024 * 1024
_DEFAULT_SCAN_TIMEOUT_SEC = 60.0

APPROVED_DIRS_ENV = "AGENTSHIELD_APPROVED_DIRS"
MAX_FILE_BYTES_ENV = "AGENTSHIELD_MAX_FILE_BYTES"
SCAN_TIMEOUT_ENV = "AGENTSHIELD_SCAN_TIMEOUT"
FLAG_REQUIRES_APPROVAL_ENV = "AGENTSHIELD_FLAG_REQUIRES_APPROVAL"

_TRUTHY = frozenset({"1", "true", "yes", "on"})


@dataclass(frozen=True)
class McpGuardSettings:
    """Runtime settings for the MCP guard. No secrets are stored or logged here."""

    approved_dir_strings: tuple[str, ...]
    max_file_bytes: int
    scan_timeout_sec: float
    flag_requires_approval: bool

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


def _parse_approved_dirs(raw: str | None) -> tuple[str, ...]:
    if raw is None or not str(raw).strip():
        return ()
    parts = [piece.strip() for piece in raw.split(os.pathsep)]
    return tuple(piece for piece in parts if piece)


def load_settings(environ: Mapping[str, str] | None = None) -> McpGuardSettings:
    """Read settings from ``environ`` (defaults to ``os.environ``)."""

    env = os.environ if environ is None else environ
    return McpGuardSettings(
        approved_dir_strings=_parse_approved_dirs(env.get(APPROVED_DIRS_ENV)),
        max_file_bytes=_parse_positive_int(env.get(MAX_FILE_BYTES_ENV), _DEFAULT_MAX_FILE_BYTES),
        scan_timeout_sec=_parse_positive_float(env.get(SCAN_TIMEOUT_ENV), _DEFAULT_SCAN_TIMEOUT_SEC),
        flag_requires_approval=_parse_flag_requires_approval(env.get(FLAG_REQUIRES_APPROVAL_ENV)),
    )