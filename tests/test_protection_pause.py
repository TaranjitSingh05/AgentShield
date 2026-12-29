from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from protection_pause import (
    PAUSE_FILE_ENV,
    is_protection_paused,
    read_pause_state,
)


def test_pause_file_expires(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "protection_pause.json"
    past = int(time.time() * 1000) - 5_000
    path.write_text(json.dumps({"paused": True, "until": past}), encoding="utf-8")
    monkeypatch.setenv(PAUSE_FILE_ENV, str(path))
    assert is_protection_paused() is False


def test_pause_file_active(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "protection_pause.json"
    future = int(time.time() * 1000) + 60_000
    path.write_text(json.dumps({"paused": True, "until": future}), encoding="utf-8")
    monkeypatch.setenv(PAUSE_FILE_ENV, str(path))
    state = read_pause_state()
    assert state.paused is True
    assert is_protection_paused() is True


def test_manual_pause_without_until(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "protection_pause.json"
    path.write_text(json.dumps({"paused": True, "until": None}), encoding="utf-8")
    monkeypatch.setenv(PAUSE_FILE_ENV, str(path))
    assert is_protection_paused() is True