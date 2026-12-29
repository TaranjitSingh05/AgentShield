"""Persist per-session taint for Claude Code hook enforcement."""

from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import asdict
from pathlib import Path

from mcp_server.session_action_state import SessionActionState
from security_engine.action_guard import TaintEvent

HOOK_STATE_DIR_ENV = "AGENTSHIELD_HOOK_STATE_DIR"
_LOCK = threading.Lock()
_SESSION_ID_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


def hook_state_dir(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(HOOK_STATE_DIR_ENV)
    if raw is not None and str(raw).strip():
        return Path(str(raw).strip())
    from agentshield_paths import hook_state_dir as default_hook_state_dir

    return default_hook_state_dir(env)


def _session_path(session_id: str, environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    base = hook_state_dir(environ)
    if base is None:
        return None
    cleaned = _SESSION_ID_SAFE.sub("_", str(session_id or "").strip())[:128] or "unknown"
    return base / f"{cleaned}.json"


def session_file_exists(
    session_id: str,
    *,
    environ: dict[str, str] | os._Environ[str] | None = None,
) -> bool:
    path = _session_path(session_id, environ)
    return path is not None and path.is_file()


def load_session(
    session_id: str,
    *,
    environ: dict[str, str] | os._Environ[str] | None = None,
) -> SessionActionState:
    path = _session_path(session_id, environ)
    if path is None or not path.is_file():
        return SessionActionState(session_id=str(session_id or "unknown"))
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return SessionActionState(session_id=str(session_id or "unknown"))
    if not isinstance(raw, dict):
        return SessionActionState(session_id=str(session_id or "unknown"))
    events: list[TaintEvent] = []
    for item in raw.get("taint_events") or []:
        if not isinstance(item, dict):
            continue
        events.append(
            TaintEvent(
                source_type=str(item.get("source_type") or ""),
                source_label=str(item.get("source_label") or ""),
                decision=str(item.get("decision") or ""),
                reason=str(item.get("reason") or ""),
            )
        )
    return SessionActionState(
        session_id=str(raw.get("session_id") or session_id or "unknown"),
        tainted=bool(raw.get("tainted")),
        taint_events=events,
    )


def save_session(
    session: SessionActionState,
    *,
    environ: dict[str, str] | os._Environ[str] | None = None,
    pending: dict[str, dict[str, str]] | None = None,
) -> None:
    path = _session_path(session.session_id, environ)
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, object] = {
        "session_id": session.session_id,
        "tainted": session.tainted,
        "taint_events": [asdict(event) for event in session.taint_events],
    }
    if pending is not None:
        payload["pending_exposures"] = pending
    tmp = path.with_suffix(".json.tmp")
    with _LOCK:
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)


def load_pending_exposures(
    session_id: str,
    *,
    environ: dict[str, str] | os._Environ[str] | None = None,
) -> dict[str, dict[str, str]]:
    path = _session_path(session_id, environ)
    if path is None or not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    pending = raw.get("pending_exposures")
    if not isinstance(pending, dict):
        return {}
    return {str(k): v for k, v in pending.items() if isinstance(v, dict)}


def stash_pending_exposure(
    session_id: str,
    tool_use_id: str,
    *,
    decision: str,
    source_type: str,
    source_label: str,
    reason: str,
    environ: dict[str, str] | os._Environ[str] | None = None,
) -> None:
    session = load_session(session_id, environ=environ)
    pending = load_pending_exposures(session_id, environ=environ)
    pending[str(tool_use_id)] = {
        "decision": decision,
        "source_type": source_type,
        "source_label": source_label,
        "reason": reason,
    }
    save_session(session, environ=environ, pending=pending)


def pop_pending_exposure(
    session_id: str,
    tool_use_id: str,
    *,
    environ: dict[str, str] | os._Environ[str] | None = None,
) -> dict[str, str] | None:
    session = load_session(session_id, environ=environ)
    pending = load_pending_exposures(session_id, environ=environ)
    entry = pending.pop(str(tool_use_id), None)
    save_session(session, environ=environ, pending=pending)
    return entry