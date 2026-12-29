from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from agentshield_paths import USER_DATA_DIR_ENV
from protection_pause import is_protection_paused, read_pause_state
from tests.control_fixtures import write_control_secret, write_signed_pause


def test_pause_file_expires(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = write_control_secret(tmp_path)
    past = int(time.time() * 1000) - 5_000
    path = write_signed_pause(tmp_path, secret=secret, paused=True, until_ms=past)
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(tmp_path))
    assert is_protection_paused() is False


def test_pause_file_active(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = write_control_secret(tmp_path)
    future = int(time.time() * 1000) + 60_000
    path = write_signed_pause(tmp_path, secret=secret, paused=True, until_ms=future)
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(tmp_path))
    state = read_pause_state()
    assert state.paused is True
    assert is_protection_paused() is True


def test_manual_pause_without_signature_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_control_secret(tmp_path)
    path = tmp_path / "protection_pause.json"
    path.write_text(json.dumps({"paused": True, "until": None}), encoding="utf-8")
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(tmp_path))
    assert is_protection_paused() is False