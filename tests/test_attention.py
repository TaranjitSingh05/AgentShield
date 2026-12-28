from __future__ import annotations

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
SECRET = "UNIQUE_ATTENTION_SECRET_DO_NOT_STORE"


def _stub(*, decision: ScanDecision, status: ScanStatus = ScanStatus.OK) -> DocumentScanResult:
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
    def fake_text(text: str, config=None) -> DocumentScanResult:
        lowered = text.lower()
        if "fail" in lowered:
            return _stub(decision=ScanDecision.ALLOW, status=ScanStatus.FAILED)
        if "flag" in lowered:
            return _stub(decision=ScanDecision.FLAG)
        if "block" in lowered:
            return _stub(decision=ScanDecision.BLOCK)
        return _stub(decision=ScanDecision.ALLOW)

    def fake_doc(source, filename=None, config=None) -> DocumentScanResult:
        text = Path(source).read_text(encoding="utf-8")
        return fake_text(text)

    def fake_config(strategy: ScanStrategy) -> ScannerConfig:
        return ScannerConfig(strategy=strategy, thresholds=ThresholdConfig(), classifier=None)

    return create_app(
        api_key=API_KEY,
        database_path=tmp_path / "scans.sqlite",
        scan_plain_text_fn=fake_text,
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


def _kinds(body):
    return [item["kind"] for item in body["items"]]


def test_attention_requires_api_key(client):
    assert client.get("/attention").status_code == 401


def test_flagged_scan_needs_attention_until_reviewed(client):
    scanned = client.post("/scan/text", json={"text": "please FLAG this"}, headers=_auth())
    assert scanned.status_code == 200
    scan_id = scanned.get_json()["id"]
    listed = client.get("/attention", headers=_auth()).get_json()
    assert listed["unreviewed_count"] == 1
    assert listed["counts"]["flagged"] == 1
    assert SECRET not in str(listed)
    assert listed["items"][0]["kind"] == "flagged"

    reviewed = client.post(
        "/attention/review",
        json={"kind": "scan", "id": scan_id, "action": "reviewed"},
        headers=_auth(),
    )
    assert reviewed.status_code == 200
    assert reviewed.get_json()["unreviewed_count"] == 0
    again = client.get(f"/results/{scan_id}", headers=_auth()).get_json()
    assert again["decision"] == "flag"
    assert client.get("/attention", headers=_auth()).get_json()["unreviewed_count"] == 0


def test_blocked_scan_review_does_not_allow_the_file(client):
    scanned = client.post("/scan/text", json={"text": "BLOCK this"}, headers=_auth())
    scan_id = scanned.get_json()["id"]
    body = client.get("/attention", headers=_auth()).get_json()
    assert body["counts"]["blocked"] == 1
    client.post(
        "/attention/review",
        json={"kind": "scan", "id": scan_id, "action": "reviewed"},
        headers=_auth(),
    )
    stored = client.get(f"/results/{scan_id}", headers=_auth()).get_json()
    assert stored["decision"] == "block"
    assert client.get("/attention", headers=_auth()).get_json()["items"] == []


def test_failed_scan_needs_attention(client):
    scanned = client.post("/scan/text", json={"text": "this will FAIL"}, headers=_auth())
    assert scanned.status_code == 200
    body = client.get("/attention", headers=_auth()).get_json()
    assert body["counts"]["failed"] == 1
    assert body["items"][0]["kind"] == "failed"
    scan_id = scanned.get_json()["id"]
    client.post(
        "/attention/review",
        json={"kind": "scan", "id": scan_id, "action": "dismissed"},
        headers=_auth(),
    )
    assert client.get("/attention", headers=_auth()).get_json()["unreviewed_count"] == 0
    stored = client.get(f"/results/{scan_id}", headers=_auth()).get_json()
    assert stored["status"] == "failed"


def test_quarantine_needs_attention_and_review_does_not_restore(client, app, tmp_path: Path):
    watched = tmp_path / "inbox"
    watched.mkdir()
    original = watched / "bad.txt"
    original.write_text("BLOCK", encoding="utf-8")
    client.post("/watcher/folders", json={"path": str(watched)}, headers=_auth())
    runtime = app.config["WATCHER"]
    runtime.settings = replace(runtime.settings, settle_seconds=0, max_files_per_tick=20)
    runtime.tick()

    held = client.get("/watcher/quarantine", headers=_auth()).get_json()["results"]
    assert len(held) == 1
    item_id = held[0]["id"]
    scan_id = held[0]["scan_id"]
    attention = client.get("/attention", headers=_auth()).get_json()
    assert attention["counts"]["quarantine"] == 1
    assert "quarantine" in _kinds(attention)
    assert attention["counts"]["blocked"] == 0

    reviewed = client.post(
        "/attention/review",
        json={"kind": "quarantine", "id": item_id, "action": "reviewed"},
        headers=_auth(),
    )
    assert reviewed.status_code == 200
    assert reviewed.get_json()["unreviewed_count"] == 0
    still_held = client.get("/watcher/quarantine", headers=_auth()).get_json()["results"]
    assert len(still_held) == 1
    assert still_held[0]["id"] == item_id
    assert not original.exists()
    stored = client.get(f"/results/{scan_id}", headers=_auth()).get_json()
    assert stored["decision"] == "block"
    status = client.get("/watcher/status", headers=_auth()).get_json()
    assert status["quarantine_count"] == 1


def test_flagged_watched_file_needs_attention(client, app, tmp_path: Path):
    watched = tmp_path / "inbox"
    watched.mkdir()
    (watched / "flag.txt").write_text("FLAG", encoding="utf-8")
    client.post("/watcher/folders", json={"path": str(watched)}, headers=_auth())
    runtime = app.config["WATCHER"]
    runtime.settings = replace(runtime.settings, settle_seconds=0, max_files_per_tick=20)
    runtime.tick()
    flagged = client.get("/watcher/flagged", headers=_auth()).get_json()["results"][0]
    attention = client.get("/attention", headers=_auth()).get_json()
    assert attention["counts"]["flagged"] == 1
    client.post(
        "/attention/review",
        json={"kind": "flagged", "id": flagged["id"], "action": "reviewed"},
        headers=_auth(),
    )
    assert client.get("/attention", headers=_auth()).get_json()["unreviewed_count"] == 0
    still = client.get("/watcher/flagged", headers=_auth()).get_json()["results"]
    assert len(still) == 1
    stored = client.get(f"/results/{flagged['scan_id']}", headers=_auth()).get_json()
    assert stored["decision"] == "flag"


def test_mark_all_reviews_flagged_and_blocked(client):
    client.post("/scan/text", json={"text": "FLAG one"}, headers=_auth())
    client.post("/scan/text", json={"text": "BLOCK two"}, headers=_auth())
    client.post("/scan/text", json={"text": "hello allow"}, headers=_auth())
    before = client.get("/attention", headers=_auth()).get_json()
    assert before["unreviewed_count"] == 2
    marked = client.post("/attention/review-all", json={"action": "reviewed"}, headers=_auth())
    assert marked.status_code == 200
    assert marked.get_json()["unreviewed_count"] == 0
    stats = client.get("/stats", headers=_auth()).get_json()
    assert stats["flagged"] == 1
    assert stats["blocked"] == 1
    assert stats["allowed"] == 1


def test_dismiss_old_test_scan(client):
    scanned = client.post("/scan/text", json={"text": "FLAG test"}, headers=_auth())
    scan_id = scanned.get_json()["id"]
    dismissed = client.post(
        "/attention/review",
        json={"kind": "scan", "id": scan_id, "action": "dismissed"},
        headers=_auth(),
    )
    assert dismissed.status_code == 200
    assert dismissed.get_json()["unreviewed_count"] == 0
    stored = client.get(f"/results/{scan_id}", headers=_auth()).get_json()
    assert stored["decision"] == "flag"


def test_watcher_error_stays_until_the_check_recovers(client, app):
    app.config["WATCHER"].last_error = "tick_failed"
    body = client.get("/attention", headers=_auth()).get_json()
    assert body["counts"]["watcher_error"] == 1
    assert body["items"][0]["reviewable"] is False
    marked = client.post("/attention/review-all", json={"action": "reviewed"}, headers=_auth())
    assert marked.get_json()["counts"]["watcher_error"] == 1
    app.config["WATCHER"].last_error = None
    recovered = client.get("/attention", headers=_auth()).get_json()
    assert recovered["unreviewed_count"] == 0


def test_review_survives_store_reload(tmp_path: Path):
    db_path = tmp_path / "scans.sqlite"

    def build():
        return create_app(
            api_key=API_KEY,
            database_path=db_path,
            scan_plain_text_fn=lambda text, config=None: _stub(decision=ScanDecision.FLAG),
            scan_document_fn=lambda source, filename=None, config=None: _stub(decision=ScanDecision.FLAG),
            make_scanner_config=lambda strategy: ScannerConfig(
                strategy=strategy, thresholds=ThresholdConfig(), classifier=None
            ),
            testing=True,
            quarantine_path=tmp_path / "quarantine",
        )

    first = build()
    client = first.test_client()
    scanned = client.post("/scan/text", json={"text": "FLAG"}, headers=_auth())
    scan_id = scanned.get_json()["id"]
    client.post(
        "/attention/review",
        json={"kind": "scan", "id": scan_id, "action": "reviewed"},
        headers=_auth(),
    )

    second = build()
    later = second.test_client().get("/attention", headers=_auth()).get_json()
    assert later["unreviewed_count"] == 0
    stored = second.test_client().get(f"/results/{scan_id}", headers=_auth()).get_json()
    assert stored["decision"] == "flag"
