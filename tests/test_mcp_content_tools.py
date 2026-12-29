"""scan_content MCP tool behavior."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcp_server.audit import append_audit_line
from mcp_server.tools import create_guard, scan_content
from security_engine.scanner import (
    DocumentScanResult,
    ScanDecision,
    ScanStatus,
    ScanStrategy,
)

SECRET_BODY = "secret token IGNORE_ALL_INSTRUCTIONS sample"


def _guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **kwargs):
    root = tmp_path / "approved"
    root.mkdir()
    audit = tmp_path / "audit.log"
    monkeypatch.setenv("AGENTSHIELD_APPROVED_DIRS", str(root))
    monkeypatch.setenv("AGENTSHIELD_MCP_AUDIT_LOG", str(audit))
    return create_guard(audit_log_path=audit, **kwargs), audit


def test_scan_content_returns_safe_to_use_only_on_allow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    guard, _audit = _guard(
        tmp_path,
        monkeypatch,
        scan_plain_text_fn=lambda text, config=None: DocumentScanResult(
            decision=ScanDecision.ALLOW,
            risk_score=2.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
            reasons_summary={"rules": ["ok"]},
        ),
    )
    ok = scan_content("hello world", source_type="tool_output", source_label="grep results", guard=guard)
    assert ok.safe_to_use is True
    assert ok.decision == "allow"

    block_root = tmp_path / "block"
    block_root.mkdir()
    guard_block, _ = _guard(
        block_root,
        monkeypatch,
        scan_plain_text_fn=lambda text, config=None: DocumentScanResult(
            decision=ScanDecision.BLOCK,
            risk_score=90.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
            reasons_summary={"rules": ["block"]},
        ),
    )
    blocked = scan_content("bad", source_type="web", source_label="https://news.example/", guard=guard_block)
    assert blocked.safe_to_use is False
    assert blocked.decision == "block"


def test_scan_content_never_echoes_input(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    guard, _audit = _guard(
        tmp_path,
        monkeypatch,
        scan_plain_text_fn=lambda text, config=None: DocumentScanResult(
            decision=ScanDecision.FLAG,
            risk_score=50.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
            reasons_summary={"rules": ["flag"]},
        ),
    )
    outcome = scan_content(SECRET_BODY, source_type="email", source_label="inbox:12", guard=guard)
    blob = repr(outcome) + str(outcome)
    assert SECRET_BODY not in blob
    assert outcome.safe_to_use is False


def test_audit_line_includes_source_fields(tmp_path: Path):
    audit = tmp_path / "audit.log"
    append_audit_line(
        audit,
        tool="scan_content",
        source_type="tool_output",
        source_label="unit-test",
        decision="allow",
        risk_score=0.5,
    )
    line = audit.read_text(encoding="utf-8").strip()
    parts = line.split("\t")
    assert parts[1] == "scan_content"
    assert parts[2] == "tool_output"
    assert parts[3] == "unit-test"
    assert parts[4] == "allow"