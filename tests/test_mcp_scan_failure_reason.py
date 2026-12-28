"""MCP guard must distinguish scan engine failures from timeouts."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcp_server.audit import AUDIT_LOG_ENV
from mcp_server.config import APPROVED_DIRS_ENV
from mcp_server.tools import create_guard, secure_read_document


def _approved(tmp_path: Path) -> Path:
    root = tmp_path / "approved"
    root.mkdir()
    return root


def test_secure_read_scan_exception_is_not_reported_as_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    root = _approved(tmp_path)
    doc = root / "note.txt"
    doc.write_text("safe body\n", encoding="utf-8")

    def boom(*_args, **_kwargs):
        raise RuntimeError("SCAN_ENGINE_EXPLODED_marker")

    monkeypatch.setenv(APPROVED_DIRS_ENV, str(root))
    monkeypatch.setenv(AUDIT_LOG_ENV, str(tmp_path / "audit.log"))
    guard = create_guard(scan_document_fn=boom)

    outcome = secure_read_document(doc, guard=guard)
    assert outcome.text is None
    assert outcome.decision == "failed"
    assert "timed out" not in outcome.reason.lower()
    assert "SCAN_ENGINE_EXPLODED_marker" in outcome.reason or "scan failed" in outcome.reason.lower()