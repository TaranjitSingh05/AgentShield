"""MCP transport caps tool output size."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcp_server.config import APPROVED_DIRS_ENV, MAX_TOOL_RESULT_CHARS_ENV
from mcp_server.guards import cap_tool_result_text
from mcp_server.tools import create_guard, secure_read_document
from security_engine.scanner import DocumentScanResult, ScanDecision, ScanStatus, ScanStrategy


def test_mcp_configured_cap_matches_guard_setting(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    root = tmp_path / "approved"
    root.mkdir()
    doc = root / "big.txt"
    doc.write_text("word " * 500, encoding="utf-8")

    def allow_scan(*args, **kwargs):
        return DocumentScanResult(
            decision=ScanDecision.ALLOW,
            risk_score=1.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
        )

    monkeypatch.setenv(APPROVED_DIRS_ENV, str(root))
    monkeypatch.setenv(MAX_TOOL_RESULT_CHARS_ENV, "80")
    guard = create_guard(scan_document_fn=allow_scan)
    outcome = secure_read_document(doc, guard=guard)
    assert outcome.decision == "allow"
    assert outcome.text is not None
    capped = cap_tool_result_text(outcome.text, limit=guard.settings.max_tool_result_chars)
    assert len(capped) <= 80