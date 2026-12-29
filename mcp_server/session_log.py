"""Record MCP stdio session starts (timestamp only; no secrets)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

SESSION_LOG_ENV = "AGENTSHIELD_MCP_SESSION_LOG"


def session_log_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(SESSION_LOG_ENV)
    if raw is not None and str(raw).strip():
        return Path(str(raw).strip())
    from agentshield_paths import mcp_session_log_path

    return mcp_session_log_path(env)


def record_session_start(environ: dict[str, str] | os._Environ[str] | None = None) -> None:
    path = session_log_path(environ)
    if path is None:
        return
    env = os.environ if environ is None else environ
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    client_id = str(env.get("AGENTSHIELD_MCP_CLIENT_ID", "")).strip()
    line = f"{timestamp}\t{client_id}\n" if client_id else f"{timestamp}\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = line.encode("utf-8")
        with path.open("ab") as handle:
            handle.write(encoded)
            handle.flush()
    except OSError:
        pass


def read_last_session_start(environ: dict[str, str] | os._Environ[str] | None = None) -> str | None:
    path = session_log_path(environ)
    if path is None or not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    last = lines[-1]
    return last.split("\t", 1)[0].strip() or last