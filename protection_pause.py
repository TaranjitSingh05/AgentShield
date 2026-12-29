"""Shared protection-pause state (desktop writes; API and MCP guard read)."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

PAUSE_FILE_ENV = "AGENTSHIELD_PROTECTION_PAUSE_FILE"


@dataclass(frozen=True)
class ProtectionPauseState:
    paused: bool
    until_ms: int | None = None
    note: str = ""


def pause_file_path(environ: Mapping[str, str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = str(env.get(PAUSE_FILE_ENV, "")).strip()
    if not raw:
        return None
    return Path(raw)


def read_pause_state(environ: Mapping[str, str] | None = None) -> ProtectionPauseState:
    path = pause_file_path(environ)
    if path is None or not path.is_file():
        return ProtectionPauseState(paused=False)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ProtectionPauseState(paused=False)
    if not isinstance(raw, dict):
        return ProtectionPauseState(paused=False)
    paused = bool(raw.get("paused"))
    until_ms = raw.get("until")
    until_value: int | None
    if until_ms is None or until_ms == "":
        until_value = None
    else:
        try:
            until_value = int(until_ms)
        except (TypeError, ValueError):
            until_value = None
    note = str(raw.get("note") or "").strip()
    if paused and until_value is not None and until_value <= int(time.time() * 1000):
        return ProtectionPauseState(paused=False, until_ms=until_value, note="expired")
    return ProtectionPauseState(paused=paused, until_ms=until_value, note=note)


def is_protection_paused(environ: Mapping[str, str] | None = None) -> bool:
    return read_pause_state(environ).paused