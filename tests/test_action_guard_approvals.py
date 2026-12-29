"""Approvals queue, timeouts, and check_action integration."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from mcp_server.approvals_io import create_pending, list_pending, resolve_pending, wait_for_decision
from mcp_server.tools import check_action, create_guard, scan_content
from security_engine.scanner import DocumentScanResult, ScanDecision, ScanStatus, ScanStrategy


def _env_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "approved"
    root.mkdir()
    policy = tmp_path / "policy.json"
    approvals = tmp_path / "approvals.json"
    denylist = tmp_path / "denylist.json"
    audit = tmp_path / "audit.log"
    policy.write_text(
        json.dumps(
            {
                "enabled": True,
                "approvalTimeoutSec": 8,
                "taintedOutbound": "require_approval",
                "taintedDestructive": "deny",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENTSHIELD_APPROVED_DIRS", str(root))
    monkeypatch.setenv("AGENTSHIELD_MCP_AUDIT_LOG", str(audit))
    monkeypatch.setenv("AGENTSHIELD_ACTION_GUARD_POLICY_FILE", str(policy))
    monkeypatch.setenv("AGENTSHIELD_ACTION_APPROVALS_FILE", str(approvals))
    monkeypatch.setenv("AGENTSHIELD_ACTION_DENYLIST_FILE", str(denylist))
    return approvals


def test_approval_timeout_denies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    approvals = _env_paths(tmp_path, monkeypatch)
    pending = create_pending(
        approvals,
        session_id="s1",
        action_type="send_email",
        target="boss@example.com",
        summary="send report",
        guard_reason="tainted",
        taint_summaries=["web (block)"],
        timeout_sec=0.2,
    )
    result = wait_for_decision(approvals, pending.id, timeout_sec=0.35, poll_interval_sec=0.05)
    assert result is None
    assert list_pending(approvals) == []


def test_user_approval_allows_action(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    approvals = _env_paths(tmp_path, monkeypatch)
    guard = create_guard(audit_log_path=tmp_path / "audit.log")
    guard.session.record_exposure(
        decision="flag",
        source_type="web",
        source_label="https://x/",
        reason="flagged",
        content_delivered=False,
    )

    def approve_soon() -> None:
        import time

        time.sleep(0.15)
        items = list_pending(approvals)
        assert len(items) == 1
        resolve_pending(approvals, items[0].id, decision="approved")

    threading.Thread(target=approve_soon, daemon=True).start()
    outcome = check_action(
        "send_email",
        "team@example.com",
        "share notes",
        guard=guard,
        poll_interval_sec=0.05,
    )
    assert outcome.allowed is True
    assert outcome.decision == "allow"


def test_tainted_destructive_denied_without_approval(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _env_paths(tmp_path, monkeypatch)
    guard = create_guard(audit_log_path=tmp_path / "audit.log")
    guard.session.record_exposure(
        decision="block",
        source_type="email",
        source_label="inbox:1",
        reason="block",
        content_delivered=False,
    )
    outcome = check_action("run_command", "rm -rf /tmp/foo", "cleanup", guard=guard)
    assert outcome.allowed is False
    assert outcome.decision == "deny"


def test_scan_content_block_taints_for_later_check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _env_paths(tmp_path, monkeypatch)
    policy_file = tmp_path / "policy.json"
    policy_file.write_text(
        json.dumps(
            {
                "enabled": True,
                "approvalTimeoutSec": 8,
                "taintedOutbound": "deny",
                "taintedDestructive": "deny",
            }
        ),
        encoding="utf-8",
    )
    guard = create_guard(
        audit_log_path=tmp_path / "audit.log",
        scan_plain_text_fn=lambda text, config=None: DocumentScanResult(
            decision=ScanDecision.BLOCK,
            risk_score=99.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
            reasons_summary={"rules": ["block"]},
        ),
    )
    scan_content("payload", source_type="tool_output", source_label="curl", guard=guard)
    assert guard.session.tainted is True
    outcome = check_action("upload_or_post_data", "https://api.example/upload", "exfil", guard=guard)
    assert outcome.allowed is False
    assert outcome.decision == "deny"