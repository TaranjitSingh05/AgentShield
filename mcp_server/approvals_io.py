"""Shared approval queue between the MCP guard and the desktop dashboard."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from control_integrity import read_control_secret, verify_response_entry

APPROVALS_FILE_ENV = "AGENTSHIELD_ACTION_APPROVALS_FILE"

_POLL_INTERVAL_SEC = 0.25


@dataclass(frozen=True)
class PendingApproval:
    id: str
    session_id: str
    created_at: str
    expires_at: str
    action_type: str
    target: str
    summary: str
    guard_reason: str
    taint_summaries: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "action_type": self.action_type,
            "target": self.target,
            "summary": self.summary,
            "guard_reason": self.guard_reason,
            "taint_summaries": list(self.taint_summaries),
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> PendingApproval | None:
        try:
            return PendingApproval(
                id=str(data["id"]),
                session_id=str(data.get("session_id") or ""),
                created_at=str(data.get("created_at") or ""),
                expires_at=str(data.get("expires_at") or ""),
                action_type=str(data.get("action_type") or ""),
                target=str(data.get("target") or ""),
                summary=str(data.get("summary") or ""),
                guard_reason=str(data.get("guard_reason") or ""),
                taint_summaries=tuple(str(x) for x in (data.get("taint_summaries") or [])[:20]),
            )
        except (KeyError, TypeError):
            return None


def approvals_file_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(APPROVALS_FILE_ENV)
    if raw is not None and str(raw).strip():
        return Path(str(raw).strip())
    from agentshield_paths import action_approvals_path

    return action_approvals_path(env)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _empty_store() -> dict[str, Any]:
    return {"version": 1, "pending": [], "responses": {}}


def _read_store(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return _empty_store()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _empty_store()
    if not isinstance(raw, dict):
        return _empty_store()
    raw.setdefault("version", 1)
    raw.setdefault("pending", [])
    raw.setdefault("responses", {})
    return raw


def _write_store(path: Path, store: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(store, indent=2) + "\n").encode("utf-8")
    with path.open("a+b") as handle:
        _lock_file(handle)
        try:
            handle.seek(0)
            handle.truncate(0)
            handle.write(encoded)
            handle.flush()
        finally:
            _unlock_file(handle)


def create_pending(
    path: Path,
    *,
    session_id: str,
    action_type: str,
    target: str,
    summary: str,
    guard_reason: str,
    taint_summaries: list[str],
    timeout_sec: float,
) -> PendingApproval:
    now = datetime.now(timezone.utc)
    request_id = str(uuid.uuid4())
    expires = now.timestamp() + max(5.0, float(timeout_sec))
    expires_at = datetime.fromtimestamp(expires, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pending = PendingApproval(
        id=request_id,
        session_id=session_id,
        created_at=_utc_now(),
        expires_at=expires_at,
        action_type=action_type,
        target=target[:512],
        summary=summary[:2000],
        guard_reason=guard_reason[:500],
        taint_summaries=tuple(taint_summaries[:20]),
    )
    store = _read_store(path)
    pending_list = store.get("pending")
    if not isinstance(pending_list, list):
        pending_list = []
    pending_list.append(pending.to_dict())
    store["pending"] = pending_list
    _write_store(path, store)
    return pending


def list_pending(path: Path) -> list[PendingApproval]:
    store = _read_store(path)
    items: list[PendingApproval] = []
    for raw in store.get("pending") or []:
        if isinstance(raw, dict):
            parsed = PendingApproval.from_dict(raw)
            if parsed:
                items.append(parsed)
    return items


def resolve_pending(
    path: Path,
    request_id: str,
    *,
    decision: str,
    always_deny: bool = False,
) -> bool:
    store = _read_store(path)
    pending_list = store.get("pending")
    if not isinstance(pending_list, list):
        return False
    found: dict[str, Any] | None = None
    remaining: list[Any] = []
    for raw in pending_list:
        if not isinstance(raw, dict):
            continue
        if str(raw.get("id")) == request_id and found is None:
            found = raw
            continue
        remaining.append(raw)
    if found is None:
        return False
    responses = store.get("responses")
    if not isinstance(responses, dict):
        responses = {}
    responses[request_id] = {
        "decision": decision,
        "always_deny": bool(always_deny),
        "resolved_at": _utc_now(),
        "action_type": found.get("action_type"),
        "target": found.get("target"),
    }
    store["pending"] = remaining
    store["responses"] = responses
    _write_store(path, store)
    return True


def get_response(path: Path, request_id: str) -> dict[str, Any] | None:
    store = _read_store(path)
    responses = store.get("responses")
    if not isinstance(responses, dict):
        return None
    entry = responses.get(request_id)
    if not isinstance(entry, dict):
        return None
    secret = read_control_secret()
    if secret is None or not verify_response_entry(entry, secret):
        return None
    return entry


def wait_for_decision(
    path: Path,
    request_id: str,
    *,
    timeout_sec: float,
    poll_interval_sec: float = _POLL_INTERVAL_SEC,
) -> str | None:
    """Return approved, denied, or None on timeout."""

    deadline = time.monotonic() + max(0.0, float(timeout_sec))
    while time.monotonic() < deadline:
        store = _read_store(path)
        responses = store.get("responses")
        if isinstance(responses, dict):
            entry = responses.get(request_id)
            secret = read_control_secret()
            if isinstance(entry, dict) and secret and verify_response_entry(entry, secret):
                decision = str(entry.get("decision") or "").strip().lower()
                if decision in {"approved", "approve", "allow"}:
                    return "approved"
                if decision in {"denied", "deny"}:
                    return "denied"
        _expire_stale_pending(path, store)
        time.sleep(max(0.05, float(poll_interval_sec)))
    _timeout_pending(path, request_id)
    return None


def _expire_stale_pending(path: Path, store: dict[str, Any] | None = None) -> None:
    store = store if store is not None else _read_store(path)
    pending_list = store.get("pending")
    if not isinstance(pending_list, list):
        return
    now = datetime.now(timezone.utc)
    responses = store.get("responses")
    if not isinstance(responses, dict):
        responses = {}
    kept: list[Any] = []
    changed = False
    for raw in pending_list:
        if not isinstance(raw, dict):
            continue
        expires_at = str(raw.get("expires_at") or "")
        try:
            expires = datetime.strptime(expires_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            kept.append(raw)
            continue
        if expires <= now:
            request_id = str(raw.get("id") or "")
            if request_id and request_id not in responses:
                responses[request_id] = {
                    "decision": "denied",
                    "always_deny": False,
                    "resolved_at": _utc_now(),
                    "reason": "approval timeout",
                }
                changed = True
            continue
        kept.append(raw)
    if changed or len(kept) != len(pending_list):
        store["pending"] = kept
        store["responses"] = responses
        _write_store(path, store)


def _timeout_pending(path: Path, request_id: str) -> None:
    store = _read_store(path)
    responses = store.get("responses")
    if not isinstance(responses, dict):
        responses = {}
    if request_id in responses:
        return
    responses[request_id] = {
        "decision": "denied",
        "always_deny": False,
        "resolved_at": _utc_now(),
        "reason": "approval timeout",
    }
    pending_list = store.get("pending")
    if isinstance(pending_list, list):
        store["pending"] = [p for p in pending_list if not (isinstance(p, dict) and str(p.get("id")) == request_id)]
    store["responses"] = responses
    _write_store(path, store)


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