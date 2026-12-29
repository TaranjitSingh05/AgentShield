"""Agent-visible environment must not reveal control file locations."""

from __future__ import annotations

import json
from pathlib import Path

from agentshield_paths import USER_DATA_DIR_ENV, validate_agent_visible_environ
from agentshield_cli.hook import handle_pre_tool_use


def test_validate_agent_visible_environ_blocks_control_path_vars(tmp_path: Path) -> None:
    user_data = tmp_path / "userdata"
    user_data.mkdir()
    env = {
        "PYTHONPATH": str(tmp_path / "repo"),
        "AGENTSHIELD_MCP_URL_FETCH_ENABLED": "0",
        "AGENTSHIELD_PROTECTION_PAUSE_FILE": str(user_data / "protection_pause.json"),
    }
    violations = validate_agent_visible_environ(env)
    assert any("AGENTSHIELD_PROTECTION_PAUSE_FILE" in item for item in violations)


def test_validate_agent_visible_environ_rejects_leaked_user_data(tmp_path: Path) -> None:
    user_data = tmp_path / "hidden-userdata-77441"
    user_data.mkdir()
    env = {
        "PYTHONPATH": str(tmp_path / "repo"),
        "AGENTSHIELD_APPROVED_DIRS": str(user_data / "docs"),
        USER_DATA_DIR_ENV: str(user_data),
    }
    violations = validate_agent_visible_environ(env)
    assert any("user data" in item.lower() for item in violations)


def test_validate_agent_visible_environ_allows_minimal_mcp_env(tmp_path: Path) -> None:
    env = {
        "PYTHONPATH": str(tmp_path / "repo"),
        "AGENTSHIELD_APPROVED_DIRS": str(tmp_path / "docs"),
        "AGENTSHIELD_MCP_URL_FETCH_ENABLED": "0",
    }
    assert validate_agent_visible_environ(env) == []


def test_hook_stdout_never_includes_control_secret_path(tmp_path: Path, monkeypatch) -> None:
    user_data = tmp_path / "userdata"
    user_data.mkdir()
    (user_data / "control_secret").write_text('{"secret":"hook-test"}', encoding="utf-8")
    monkeypatch.setenv(USER_DATA_DIR_ENV, str(user_data))
    env = {"AGENTSHIELD_APPROVED_DIRS": str(tmp_path / "docs")}
    payload = {
        "hook_event_name": "PreToolUse",
        "session_id": "sess-deny-path",
        "tool_name": "Write",
        "tool_input": {"file_path": str(user_data / "protection_pause.json")},
    }
    out = handle_pre_tool_use(payload, environ={**env, USER_DATA_DIR_ENV: str(user_data)})
    assert "control_secret" not in out.lower()
    data = json.loads(out)
    assert data["hookSpecificOutput"]["permissionDecision"] == "deny"