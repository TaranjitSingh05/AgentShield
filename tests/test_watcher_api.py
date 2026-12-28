from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from backend.app import create_app
from security_engine.extraction.types import (
    DocumentLocation,
    ExtractionResult,
    ScanOutcome,
    TextChunk,
)
from security_engine.scanner import (
    ChunkScanResult,
    DocumentScanResult,
    MLDetectorOutcome,
    RuleDetectorOutcome,
    ScanDecision,
    ScanStatus,
    ScanStrategy,
    ScannerConfig,
    ThresholdConfig,
)

API_KEY = "unit-test-key"
SECRET = "UNIQUE_WATCHER_API_BODY_DO_NOT_STORE"


def _stub_result(*, decision: ScanDecision, status: ScanStatus = ScanStatus.OK) -> DocumentScanResult:
    chunk = ChunkScanResult(
        chunk_index=0,
        decision=decision if status == ScanStatus.OK else ScanDecision.BLOCK,
        risk_score=12.0 if decision == ScanDecision.ALLOW else 80.0,
        rules=RuleDetectorOutcome(risk_score=0.0, reasons=(), matches=()),
        ml=MLDetectorOutcome(
            risk_score=12.0,
            malicious_probability=0.12,
            label="benign",
            reasons=("ml stub",),
        ),
        status=status,
        error="scan failed" if status == ScanStatus.FAILED else None,
    )
    extraction = ExtractionResult(
        outcome=ScanOutcome.OK,
        chunks=[
            TextChunk(
                index=0,
                text=SECRET,
                global_char_start=0,
                global_char_end=len(SECRET),
                locations=(DocumentLocation(format="txt"),),
            )
        ],
        format="txt",
    )
    return DocumentScanResult(
        decision=decision if status == ScanStatus.OK else ScanDecision.BLOCK,
        risk_score=chunk.risk_score,
        status=status,
        strategy=ScanStrategy.WEIGHTED,
        extraction=extraction,
        chunks=[chunk],
        riskiest_chunk_index=0,
        error=chunk.error,
        reasons_summary={"rules": [], "ml": ["ml stub"]},
    )


@pytest.fixture
def app(tmp_path: Path):
    def fake_doc(source, filename=None, config=None) -> DocumentScanResult:
        text = Path(source).read_text(encoding="utf-8")
        if "BLOCK" in text:
            return _stub_result(decision=ScanDecision.BLOCK)
        if "FLAG" in text:
            return _stub_result(decision=ScanDecision.FLAG)
        if "FAIL" in text:
            return _stub_result(decision=ScanDecision.ALLOW, status=ScanStatus.FAILED)
        return _stub_result(decision=ScanDecision.ALLOW)

    def fake_config(strategy: ScanStrategy) -> ScannerConfig:
        return ScannerConfig(strategy=strategy, thresholds=ThresholdConfig(), classifier=None)

    return create_app(
        api_key=API_KEY,
        database_path=tmp_path / "scans.sqlite",
        scan_document_fn=fake_doc,
        make_scanner_config=fake_config,
        testing=True,
        quarantine_path=tmp_path / "quarantine",
    )


@pytest.fixture
def client(app):
    return app.test_client()


def _auth():
    return {"X-API-Key": API_KEY}


def test_add_folder_and_watch_events_appear_in_history(client, app, tmp_path: Path):
    watched = tmp_path / "inbox"
    watched.mkdir()
    (watched / "ok.txt").write_text("hello", encoding="utf-8")
    (watched / "flag.txt").write_text("FLAG", encoding="utf-8")
    (watched / "bad.txt").write_text("BLOCK", encoding="utf-8")

    added = client.post("/watcher/folders", json={"path": str(watched)}, headers=_auth())
    assert added.status_code == 200
    runtime = app.config["WATCHER"]
    runtime.settings = replace(runtime.settings, settle_seconds=0, max_files_per_tick=20)
    runtime.tick()

    listed = client.get("/results?source_type=watcher", headers=_auth())
    assert listed.status_code == 200
    body = listed.get_json()
    assert body["total"] == 3
    dumped = json.dumps(body)
    assert SECRET not in dumped
    names = {row["filename"] for row in body["results"]}
    assert names == {"ok.txt", "flag.txt", "bad.txt"}
    assert (watched / "ok.txt").is_file()
    assert (watched / "flag.txt").is_file()
    assert not (watched / "bad.txt").exists()

    flagged = client.get("/watcher/flagged", headers=_auth()).get_json()
    assert len(flagged["results"]) == 1
    assert flagged["results"][0]["filename"] == "flag.txt"

    held = client.get("/watcher/quarantine", headers=_auth()).get_json()
    assert len(held["results"]) == 1
    assert held["results"][0]["filename"] == "bad.txt"
    assert held["results"][0]["reason"] == "block"
    assert SECRET not in json.dumps(held)


def test_restore_from_quarantine(client, app, tmp_path: Path):
    watched = tmp_path / "inbox"
    watched.mkdir()
    original = watched / "bad.txt"
    original.write_text("BLOCK", encoding="utf-8")
    client.post("/watcher/folders", json={"path": str(watched)}, headers=_auth())
    runtime = app.config["WATCHER"]
    runtime.settings = replace(runtime.settings, settle_seconds=0, max_files_per_tick=20)
    runtime.tick()
    held = client.get("/watcher/quarantine", headers=_auth()).get_json()["results"][0]
    assert not original.exists()
    restored = client.post(f"/watcher/quarantine/{held['id']}/restore", headers=_auth())
    assert restored.status_code == 200
    payload = restored.get_json()
    assert Path(payload["restored_path"]).is_file()
    empty = client.get("/watcher/quarantine", headers=_auth()).get_json()
    assert empty["results"] == []


def test_watcher_rejects_quarantine_root(client, app):
    qpath = app.config["QUARANTINE_PATH"]
    res = client.post("/watcher/folders", json={"path": qpath}, headers=_auth())
    assert res.status_code == 400
    assert res.get_json()["code"] == "invalid_path"


def test_watcher_status_requires_key(client):
    assert client.get("/watcher/status").status_code == 401
    assert client.get("/watcher/folders").status_code == 401


def test_health_includes_watcher_without_secrets(client):
    res = client.get("/health")
    body = res.get_json()
    assert body["watcher"] in {"running", "stopped"}
    assert API_KEY not in json.dumps(body)
