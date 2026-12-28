"""Session log for MCP stdio starts."""

from __future__ import annotations

from pathlib import Path

from mcp_server.session_log import read_last_session_start, record_session_start


def test_record_session_start_appends_timestamp(tmp_path: Path):
    log_path = tmp_path / "mcp_session.log"
    env = {"AGENTSHIELD_MCP_SESSION_LOG": str(log_path)}
    record_session_start(env)
    record_session_start(env)
    text = log_path.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.strip()]
    assert len(lines) == 2
    assert lines[0].endswith("Z")
    assert read_last_session_start(env) == lines[-1]