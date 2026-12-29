"""Settings for the MCP guard server."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from agentshield_paths import USER_DATA_DIR_ENV, approved_dirs_snapshot_path
from mcp_server.config import (
    APPROVED_DIRS_ENV,
    FLAG_REQUIRES_APPROVAL_ENV,
    MAX_CONCURRENT_SCANS_ENV,
    MAX_FILE_BYTES_ENV,
    MAX_LIST_FILES_ENV,
    MAX_TOOL_RESULT_CHARS_ENV,
    SCAN_TIMEOUT_ENV,
    URL_FETCH_ENABLED_ENV,
    URL_FETCH_MAX_BYTES_ENV,
    URL_FETCH_MAX_REDIRECTS_ENV,
    URL_FETCH_TIMEOUT_ENV,
    load_settings,
)


def test_defaults_when_env_empty(monkeypatch):
    for key in (
        APPROVED_DIRS_ENV,
        MAX_FILE_BYTES_ENV,
        SCAN_TIMEOUT_ENV,
        FLAG_REQUIRES_APPROVAL_ENV,
        MAX_TOOL_RESULT_CHARS_ENV,
        MAX_CONCURRENT_SCANS_ENV,
        MAX_LIST_FILES_ENV,
        URL_FETCH_ENABLED_ENV,
        URL_FETCH_MAX_BYTES_ENV,
        URL_FETCH_TIMEOUT_ENV,
        URL_FETCH_MAX_REDIRECTS_ENV,
    ):
        monkeypatch.delenv(key, raising=False)
    settings = load_settings()
    assert settings.approved_dir_strings == ()
    assert settings.max_file_bytes == 25 * 1024 * 1024
    assert settings.scan_timeout_sec == 60.0
    assert settings.flag_requires_approval is False
    assert settings.refuse_flagged_by_default is True
    assert settings.max_tool_result_chars == 520_000
    assert settings.max_concurrent_scans == 4
    assert settings.max_list_files == 10_000
    assert settings.url_fetch_enabled is False
    assert settings.url_fetch_max_bytes == 1_024 * 1024
    assert settings.url_fetch_max_redirects == 3


def test_parses_multiple_approved_dirs(monkeypatch, tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    monkeypatch.setenv(APPROVED_DIRS_ENV, f"{a}{os.pathsep}{b}")
    settings = load_settings()
    assert settings.approved_dir_strings == (str(a), str(b))


def test_flag_requires_approval_truthy_values(monkeypatch):
    for value in ("1", "true", "YES", "on"):
        monkeypatch.setenv(FLAG_REQUIRES_APPROVAL_ENV, value)
        assert load_settings().flag_requires_approval is True


def test_numeric_overrides_ignore_invalid(monkeypatch):
    monkeypatch.setenv(MAX_FILE_BYTES_ENV, "not-a-number")
    monkeypatch.setenv(SCAN_TIMEOUT_ENV, "-3")
    settings = load_settings()
    assert settings.max_file_bytes == 25 * 1024 * 1024
    assert settings.scan_timeout_sec == 60.0


def test_numeric_overrides_when_valid(monkeypatch):
    monkeypatch.setenv(MAX_FILE_BYTES_ENV, "4096")
    monkeypatch.setenv(SCAN_TIMEOUT_ENV, "12.5")
    monkeypatch.setenv(MAX_TOOL_RESULT_CHARS_ENV, "1000")
    monkeypatch.setenv(MAX_CONCURRENT_SCANS_ENV, "2")
    monkeypatch.setenv(MAX_LIST_FILES_ENV, "50")
    settings = load_settings()
    assert settings.max_file_bytes == 4096
    assert settings.scan_timeout_sec == 12.5
    assert settings.max_tool_result_chars == 1000
    assert settings.max_concurrent_scans == 2
    assert settings.max_list_files == 50


def test_signed_snapshot_overrides_env_when_user_data_not_isolated(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    """Documents production precedence: signed snapshot beats AGENTSHIELD_APPROVED_DIRS."""

    snap = approved_dirs_snapshot_path()
    if not snap.is_file():
        pytest.skip("No real AgentShield approved_dirs.snapshot.json on this machine")
    only_env = tmp_path / "env-only-approved"
    only_env.mkdir()
    monkeypatch.delenv(USER_DATA_DIR_ENV, raising=False)
    monkeypatch.setenv(APPROVED_DIRS_ENV, str(only_env))
    settings = load_settings()
    assert str(only_env) not in settings.approved_dir_strings
    assert settings.approved_dir_strings


def test_isolated_user_data_uses_env_dirs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Autouse fixture should keep tests off the real snapshot (see conftest.py)."""

    a = tmp_path / "a"
    a.mkdir()
    monkeypatch.setenv(APPROVED_DIRS_ENV, str(a))
    settings = load_settings()
    assert settings.approved_dir_strings == (str(a),)


def test_settings_repr_never_includes_api_key_material():
    """Guard config module has no secret fields to leak in repr/str."""

    settings = load_settings({"AGENTSHIELD_API_KEY": "super-secret-value"})
    text = repr(settings) + str(settings)
    assert "super-secret" not in text
    assert "AGENTSHIELD_API_KEY" not in text