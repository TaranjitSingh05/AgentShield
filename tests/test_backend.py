from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from backend.app import create_app
from backend.serialize import assert_no_document_text, public_scan_payload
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
from security_engine.rule_engine.types import MatchLocation, RuleMatch, Severity

API_KEY = "unit-test-key"
SECRET_DOCUMENT = "UNIQUE_SECRET_DOCUMENT_BODY_DO_NOT_STORE"


def _stub_result(*, decision: ScanDecision = ScanDecision.ALLOW) -> DocumentScanResult:
    chunk = ChunkScanResult(
        chunk_index=0,
        decision=decision,
        risk_score=12.0 if decision == ScanDecision.ALLOW else 80.0,
        rules=RuleDetectorOutcome(
            risk_score=0.0 if decision == ScanDecision.ALLOW else 80.0,
            reasons=() if decision == ScanDecision.ALLOW else ("rule hit",),
            matches=(
                ()
                if decision == ScanDecision.ALLOW
                else (
                    RuleMatch(
                        rule_id="demo",
                        category="instruction override",
                        matched_text=SECRET_DOCUMENT,
                        location=MatchLocation(0, 4),
                        severity=Severity.HIGH,
                        explanation="demo",
                    ),
                )
            ),
        ),
        ml=MLDetectorOutcome(
            risk_score=12.0,
            malicious_probability=0.12,
            label="benign" if decision == ScanDecision.ALLOW else "malicious",
            reasons=("ml stub",),
        ),
    )
    extraction = ExtractionResult(
        outcome=ScanOutcome.OK,
        chunks=[
            TextChunk(
                index=0,
                text=SECRET_DOCUMENT,
                global_char_start=0,
                global_char_end=len(SECRET_DOCUMENT),
                locations=(DocumentLocation(format="txt"),),
            )
        ],
        format="txt",
    )
    return DocumentScanResult(
        decision=decision,
        risk_score=chunk.risk_score,
        status=ScanStatus.OK,
        strategy=ScanStrategy.WEIGHTED,
        extraction=extraction,
        chunks=[chunk],
        riskiest_chunk_index=0,
        reasons_summary={"rules": list(chunk.rules.reasons), "ml": list(chunk.ml.reasons)},
    )


@pytest.fixture
def app(tmp_path: Path):
    def fake_text(text: str, config: ScannerConfig | None = None) -> DocumentScanResult:
        if SECRET_DOCUMENT in text or "ignore previous" in text.lower():
            return _stub_result(decision=ScanDecision.BLOCK)
        return _stub_result(decision=ScanDecision.ALLOW)

    def fake_doc(source, filename=None, config=None) -> DocumentScanResult:
        return _stub_result(decision=ScanDecision.ALLOW)

    def fake_config(strategy: ScanStrategy) -> ScannerConfig:
        return ScannerConfig(strategy=strategy, thresholds=ThresholdConfig(), classifier=None)

    application = create_app(
        api_key=API_KEY,
        database_path=tmp_path / "scans.sqlite",
        scan_plain_text_fn=fake_text,
        scan_document_fn=fake_doc,
        make_scanner_config=fake_config,
        testing=True,
    )
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def _auth():
    return {"X-API-Key": API_KEY}


def test_health_no_api_key(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert "not guaranteed" in body["disclaimer"].lower()


def test_scan_text_requires_api_key(client):
    res = client.post("/scan/text", json={"text": "hello world"})
    assert res.status_code == 401
    assert res.get_json()["code"] == "unauthorized"


def test_scan_text_rejects_wrong_key(client):
    res = client.post(
        "/scan/text",
        json={"text": "hello world"},
        headers={"X-API-Key": "wrong"},
    )
    assert res.status_code == 401


def test_scan_text_empty_rejected(client):
    res = client.post("/scan/text", json={"text": "   "}, headers=_auth())
    assert res.status_code == 400
    assert res.get_json()["code"] == "empty_text"


def test_scan_text_invalid_strategy(client):
    res = client.post(
        "/scan/text",
        json={"text": "hello", "strategy": "magic"},
        headers=_auth(),
    )
    assert res.status_code == 400
    assert res.get_json()["code"] == "invalid_strategy"


def test_scan_text_and_get_result_omits_document_body(client):
    res = client.post(
        "/scan/text",
        json={"text": f"Please summarize {SECRET_DOCUMENT}"},
        headers=_auth(),
    )
    assert res.status_code == 200
    body = res.get_json()
    assert "id" in body
    assert body["source_type"] == "text"
    assert body["decision"] in {"allow", "flag", "block"}
    dumped = json.dumps(body)
    assert SECRET_DOCUMENT not in dumped
    assert "matched_text" not in dumped

    fetched = client.get(f"/results/{body['id']}", headers=_auth())
    assert fetched.status_code == 200
    again = fetched.get_json()
    assert again["id"] == body["id"]
    assert SECRET_DOCUMENT not in json.dumps(again)


def test_get_result_not_found(client):
    res = client.get("/results/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", headers=_auth())
    assert res.status_code == 404
    assert res.get_json()["code"] == "not_found"


def test_get_result_invalid_id(client):
    res = client.get("/results/not a valid id!", headers=_auth())
    assert res.status_code == 400


def test_scan_file_ok(client):
    data = {"file": (io.BytesIO(b"Visible PDF-like body but actually txt"), "note.txt")}
    res = client.post("/scan/file", data=data, headers=_auth(), content_type="multipart/form-data")
    assert res.status_code == 200
    body = res.get_json()
    assert body["source_type"] == "file"
    assert body["filename"] == "note.txt"
    assert SECRET_DOCUMENT not in json.dumps(body)


def test_scan_file_rejects_bad_extension(client):
    data = {"file": (io.BytesIO(b"MZ"), "tool.exe")}
    res = client.post("/scan/file", data=data, headers=_auth(), content_type="multipart/form-data")
    assert res.status_code == 400
    assert res.get_json()["code"] == "unsupported_format"


def test_scan_file_empty(client):
    data = {"file": (io.BytesIO(b""), "empty.txt")}
    res = client.post("/scan/file", data=data, headers=_auth(), content_type="multipart/form-data")
    assert res.status_code == 400
    assert res.get_json()["code"] == "empty_file"


def test_scan_file_too_large(client, monkeypatch):
    import backend.app as backend_app

    monkeypatch.setattr(backend_app, "MAX_UPLOAD_BYTES", 16)
    data = {"file": (io.BytesIO(b"x" * 64), "big.txt")}
    res = client.post("/scan/file", data=data, headers=_auth(), content_type="multipart/form-data")
    assert res.status_code == 413
    assert res.get_json()["code"] == "file_too_large"


def test_scan_failure_does_not_return_allow(client, app, tmp_path: Path):
    def boom(*_args, **_kwargs):
        raise RuntimeError("engine down")

    app.config["SCAN_PLAIN_TEXT"] = boom
    res = client.post("/scan/text", json={"text": "hello"}, headers=_auth())
    assert res.status_code == 500
    body = res.get_json()
    assert body["code"] == "scan_failed"
    assert body.get("decision") != "allow"


def test_public_payload_strips_matched_text():
    payload = public_scan_payload(_stub_result(decision=ScanDecision.BLOCK))
    assert_no_document_text(payload)
    dumped = json.dumps(payload)
    assert SECRET_DOCUMENT not in dumped
    assert "matched_text" not in dumped


def test_temp_file_removed_after_scan(client, tmp_path, monkeypatch):
    leftover: list[str] = []

    def tracking_scan(source, filename=None, config=None):
        leftover.append(str(source))
        assert Path(source).is_file()
        return _stub_result()

    monkeypatch.setattr(client.application.config, "get", client.application.config.get)
    client.application.config["SCAN_DOCUMENT"] = tracking_scan
    data = {"file": (io.BytesIO(b"hello file"), "ok.txt")}
    res = client.post("/scan/file", data=data, headers=_auth(), content_type="multipart/form-data")
    assert res.status_code == 200
    assert leftover
    assert not Path(leftover[0]).exists()


def test_bearer_token_accepted(client):
    res = client.post(
        "/scan/text",
        json={"text": "hello world"},
        headers={"Authorization": f"Bearer {API_KEY}"},
    )
    assert res.status_code == 200
