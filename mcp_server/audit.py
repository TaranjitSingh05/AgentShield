"""Append-only audit log for MCP guard tool calls (no document bodies or secrets)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

AUDIT_LOG_ENV = "AGENTSHIELD_MCP_AUDIT_LOG"


def default_audit_log_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    raw = env.get(AUDIT_LOG_ENV)
    if raw is not None and str(raw).strip():
        return Path(str(raw).strip())
    from agentshield_paths import mcp_audit_log_path

    return mcp_audit_log_path(env)


def append_audit_line(
    log_path: Path,
    *,
    tool: str,
    source_type: str,
    source_label: str,
    decision: str,
    risk_score: float | None,
) -> None:
    """Append one tab-separated line; safe under concurrent calls in one or more processes."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    score_field = "" if risk_score is None else f"{risk_score:.4f}".rstrip("0").rstrip(".")
    safe_tool = _field(tool)
    safe_type = _field(source_type)
    safe_label = _field(source_label)
    safe_decision = _field(decision)
    line = f"{timestamp}\t{safe_tool}\t{safe_type}\t{safe_label}\t{safe_decision}\t{score_field}\n"
    encoded = line.encode("utf-8", errors="replace")
    with log_path.open("a+b") as handle:
        _lock_file(handle)
        try:
            handle.seek(0, os.SEEK_END)
            handle.write(encoded)
            handle.flush()
        finally:
            _unlock_file(handle)


def _field(value: str) -> str:
    cleaned = value.replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return cleaned.strip()[:256]


def _lock_file(handle) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)


def _unlock_file(handle) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)