"""Approved-folder safety rules."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from approved_folder_policy import (
    APPROVED_FOLDER_HINT,
    SECRET_FILE_READ_REASON,
    assess_folder_for_approval,
    folder_contains_secret_like_entries,
    is_drive_root,
    is_secret_like_name,
    is_secret_like_path,
    is_user_home_directory,
)
from mcp_server.tools import create_guard, list_approved_documents, secure_read_document
from security_engine.scanner import DocumentScanResult, ScanDecision, ScanStatus, ScanStrategy


def test_refuses_drive_root(tmp_path: Path):
    if os.name != "nt":
        pytest.skip("drive-root check is platform-specific in fixtures")
    assessment = assess_folder_for_approval(Path("C:\\"))
    assert assessment.ok is False
    assert "drive" in assessment.message.lower()
    assert APPROVED_FOLDER_HINT in assessment.message


def test_refuses_user_home():
    home = Path.home()
    assessment = assess_folder_for_approval(home)
    assert assessment.ok is False
    assert is_user_home_directory(home)
    assert "profile" in assessment.message.lower() or "user" in assessment.message.lower()


def test_refuses_project_root_with_git(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    assessment = assess_folder_for_approval(repo)
    assert assessment.ok is False
    assert "project" in assessment.message.lower() or "repository" in assessment.message.lower()


def test_refuses_project_root_with_package_json(tmp_path: Path):
    root = tmp_path / "node-app"
    root.mkdir()
    (root / "package.json").write_text("{}", encoding="utf-8")
    assessment = assess_folder_for_approval(root)
    assert assessment.ok is False


def test_refuses_folder_containing_env_file(tmp_path: Path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / ".env").write_text("SECRET=1\n", encoding="utf-8")
    assert folder_contains_secret_like_entries(folder)
    assessment = assess_folder_for_approval(folder)
    assert assessment.ok is False
    assert ".env" in assessment.message or "secret" in assessment.message.lower()


def test_accepts_dedicated_empty_folder(tmp_path: Path):
    folder = tmp_path / "agentshield-approved"
    folder.mkdir()
    assessment = assess_folder_for_approval(folder)
    assert assessment.ok is True


def test_secret_name_patterns():
    assert is_secret_like_name(".env")
    assert is_secret_like_name(".env.local")
    assert is_secret_like_name("server.pem")
    assert is_secret_like_name("id_rsa")
    assert is_secret_like_name("credentials.json")
    assert is_secret_like_path("notes/.env")


def test_secure_read_refuses_env_in_approved_folder(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    from mcp_server.audit import AUDIT_LOG_ENV
    from mcp_server.config import APPROVED_DIRS_ENV

    root = tmp_path / "approved"
    root.mkdir()
    secret_file = root / ".env"
    secret_file.write_text("TOKEN=abc\n", encoding="utf-8")
    monkeypatch.setenv(APPROVED_DIRS_ENV, str(root))
    monkeypatch.setenv(AUDIT_LOG_ENV, str(tmp_path / "audit.log"))
    guard = create_guard(
        scan_document_fn=lambda *a, **k: DocumentScanResult(
            decision=ScanDecision.ALLOW,
            risk_score=0.0,
            status=ScanStatus.OK,
            strategy=ScanStrategy.WEIGHTED,
        )
    )
    outcome = secure_read_document(secret_file, guard=guard)
    assert outcome.decision == "refused"
    assert SECRET_FILE_READ_REASON in (outcome.reason or "")


def test_list_approved_skips_secret_like_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from mcp_server.audit import AUDIT_LOG_ENV
    from mcp_server.config import APPROVED_DIRS_ENV

    root = tmp_path / "approved"
    root.mkdir()
    (root / "memo.txt").write_text("ok\n", encoding="utf-8")
    (root / ".env").write_text("x\n", encoding="utf-8")
    (root / "private.pem").write_bytes(b"---")
    monkeypatch.setenv(APPROVED_DIRS_ENV, str(root))
    monkeypatch.setenv(AUDIT_LOG_ENV, str(tmp_path / "audit.log"))
    guard = create_guard()
    names = {entry.relative_name for entry in list_approved_documents(guard=guard)}
    assert names == {"memo.txt"}