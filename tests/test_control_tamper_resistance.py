from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from agentshield_cli.hook import handle_pre_tool_use
from control_integrity import build_signed_envelope
from mcp_server.tools import create_guard, secure_read_document
from protection_pause import PAUSE_FILE_ENV, is_protection_paused
from tests.control_fixtures import (
    guard_env_base,
    write_control_secret,
    write_signed_pause,
    write_signed_snapshot,
)


def test_unsigned_pause_file_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_control_secret(tmp_path)
    pause = tmp_path / "protection_pause.json"
    future = int(time.time() * 1000) + 60_000
    pause.write_text(json.dumps({"paused": True, "until": future}), encoding="utf-8")
    monkeypatch.setenv(PAUSE_FILE_ENV, str(pause))
    assert is_protection_paused() is False


def test_forged_pause_signature_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_control_secret(tmp_path)
    future = int(time.time() * 1000) + 60_000
    pause = tmp_path / "protection_pause.json"
    payload = {
        "paused": True,
        "until": future,
        "note": "evil",
        "started_at_ms": int(time.time() * 1000),
        "updated_at": "2020-01-01T00:00:00Z",
    }
    bad = build_signed_envelope(payload, b"wrong-secret")
    pause.write_text(json.dumps(bad, indent=2), encoding="utf-8")
    monkeypatch.setenv(PAUSE_FILE_ENV, str(pause))
    assert is_protection_paused() is False


def test_future_pause_expiry_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = write_control_secret(tmp_path)
    future = int(time.time() * 1000) + (3 * 60 * 60 * 1000)
    pause = write_signed_pause(tmp_path, secret=secret, paused=True, until_ms=future)
    monkeypatch.setenv(PAUSE_FILE_ENV, str(pause))
    assert is_protection_paused() is False


def test_valid_signed_pause_is_honored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = write_control_secret(tmp_path)
    future = int(time.time() * 1000) + 15 * 60 * 1000
    pause = write_signed_pause(tmp_path, secret=secret, paused=True, until_ms=future)
    monkeypatch.setenv(PAUSE_FILE_ENV, str(pause))
    assert is_protection_paused() is True


def test_secure_read_refuses_control_file_in_approved_folder(tmp_path: Path) -> None:
    secret = b"control-secret"
    user = tmp_path / "userdata"
    user.mkdir()
    approved = tmp_path / "approved"
    approved.mkdir()
    (approved / "note.txt").write_text("hello\n", encoding="utf-8")

    write_control_secret(user, secret)
    pause = write_signed_pause(user, secret=secret, paused=False, until_ms=None)
    env = guard_env_base(user, approved, secret=secret)
    env["AGENTSHIELD_PROTECTION_PAUSE_FILE"] = str(pause)
    env["AGENTSHIELD_APPROVED_DIRS_SNAPSHOT"] = str(write_signed_snapshot(user, secret, approved))

    control_copy = approved / "protection_pause.json"
    control_copy.write_text("{}", encoding="utf-8")

    guard = create_guard(environ=env)
    outcome = secure_read_document(str(control_copy), guard=guard)
    assert outcome.decision == "refused"
    assert "control" in outcome.reason.lower()


def test_hook_blocks_write_to_pause_file(tmp_path: Path) -> None:
    secret = b"hook-secret"
    user = tmp_path / "userdata"
    user.mkdir()
    approved = tmp_path / "approved"
    approved.mkdir()
    write_control_secret(user, secret)
    pause = write_signed_pause(user, secret=secret, paused=False, until_ms=None)
    env = guard_env_base(user, approved, secret=secret)
    env["AGENTSHIELD_PROTECTION_PAUSE_FILE"] = str(pause)
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(pause)},
        "session_id": "sess",
        "tool_use_id": "tu1",
    }
    raw = handle_pre_tool_use(payload, environ=env)
    parsed = json.loads(raw)
    assert parsed["hookSpecificOutput"]["permissionDecision"] == "deny"