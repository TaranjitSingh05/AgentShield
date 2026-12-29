"""Shared protection-pause state (desktop signs; API and MCP guard verify)."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from control_integrity import MAX_PAUSE_DURATION_MS, read_signed_envelope

PAUSE_FILE_ENV = "AGENTSHIELD_PROTECTION_PAUSE_FILE"


@dataclass(frozen=True)
class ProtectionPauseState:
    paused: bool
    until_ms: int | None = None
    note: str = ""
    verify_error: str = ""


def pause_file_path(environ: Mapping[str, str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = str(env.get(PAUSE_FILE_ENV, "")).strip()
    if raw:
        return Path(raw)
    from agentshield_paths import protection_pause_path

    return protection_pause_path(env)


def _validate_pause_payload(payload: dict, *, now_ms: int) -> ProtectionPauseState:
    paused = bool(payload.get("paused"))
    if not paused:
        return ProtectionPauseState(paused=False)

    until_ms = payload.get("until")
    started_ms = payload.get("started_at_ms")
    try:
        until_value = int(until_ms)
    except (TypeError, ValueError):
        return ProtectionPauseState(paused=False, verify_error="pause missing expiry")

    if until_value <= now_ms:
        return ProtectionPauseState(paused=False, until_ms=until_value, note="expired")

    if until_value > now_ms + MAX_PAUSE_DURATION_MS + 5_000:
        return ProtectionPauseState(paused=False, verify_error="pause expiry too far in future")

    if started_ms is not None:
        try:
            started_value = int(started_ms)
        except (TypeError, ValueError):
            started_value = None
        if started_value is not None:
            if started_value > now_ms + 60_000:
                return ProtectionPauseState(paused=False, verify_error="pause start in future")
            if until_value <= started_value:
                return ProtectionPauseState(paused=False, verify_error="invalid pause window")
            if until_value - started_value > MAX_PAUSE_DURATION_MS + 5_000:
                return ProtectionPauseState(paused=False, verify_error="pause exceeds maximum length")

    note = str(payload.get("note") or "").strip()
    return ProtectionPauseState(paused=True, until_ms=until_value, note=note)


def read_pause_state(environ: Mapping[str, str] | None = None) -> ProtectionPauseState:
    path = pause_file_path(environ)
    if path is None or not path.is_file():
        return ProtectionPauseState(paused=False)

    payload, err = read_signed_envelope(path, environ=environ)
    if payload is None:
        return ProtectionPauseState(paused=False, verify_error=err or "unsigned pause")

    now_ms = int(time.time() * 1000)
    return _validate_pause_payload(payload, now_ms=now_ms)


def is_protection_paused(environ: Mapping[str, str] | None = None) -> bool:
    return read_pause_state(environ).paused