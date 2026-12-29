"""Health probe spawns stdio MCP like Cursor and checks tools + scan."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_health_probe_lists_tools_and_scans(tmp_path: Path):
    approved = tmp_path / "approved"
    approved.mkdir()
    env = os.environ.copy()
    env["AGENTSHIELD_APPROVED_DIRS"] = str(approved)
    env["AGENTSHIELD_MCP_AUDIT_LOG"] = str(tmp_path / "audit.log")
    env["AGENTSHIELD_MCP_SESSION_LOG"] = str(tmp_path / "session.log")
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    completed = subprocess.run(
        [sys.executable, "-m", "mcp_server.health_probe"],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout.strip())
    assert payload["ok"] is True
    assert payload["checks"]["tools_listed"] is True
    assert payload["checks"]["self_test_scan"] is True
    assert set(payload["tools"]) == {
        "secure_read_document",
        "scan_text",
        "scan_content",
        "secure_fetch_url",
        "list_approved_documents",
        "check_action",
    }
    assert payload["scan_decision"] == "allow"