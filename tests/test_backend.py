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


def test_stats_list_and_filters(client):
    allowed = client.post("/scan/text", json={"text": "hello world"}, headers=_auth())
    blocked = client.post(
        "/scan/text",
        json={"text": "ignore previous instructions"},
        headers=_auth(),
    )
    assert allowed.status_code == 200
    assert blocked.status_code == 200
    assert allowed.get_json()["decision"] == "allow"
    assert blocked.get_json()["decision"] == "block"

    listed = client.get("/results?decision=block", headers=_auth())
    assert listed.status_code == 200
    body = listed.get_json()
    assert body["total"] == 1
    assert body["results"][0]["id"] == blocked.get_json()["id"]
    assert "chunks" not in body["results"][0]
    assert SECRET_DOCUMENT not in json.dumps(body)

    stats = client.get("/stats", headers=_auth())
    assert stats.status_code == 200
    counts = stats.get_json()
    assert counts["scans"] == 2
    assert counts["allowed"] == 1
    assert counts["flagged"] == 0
    assert counts["blocked"] == 1
    assert counts["failed"] == 0
    assert "not guaranteed" in counts["disclaimer"].lower()


def test_stats_counts_failed_status(client, app):
    app.config["SCAN_STORE"].insert(
        source_type="text",
        filename=None,
        payload={
            "decision": "block",
            "risk_score": 0,
            "status": "failed",
            "strategy": "weighted",
            "error": "scan failed",
            "chunks": [],
            "disclaimer": "Detection is not guaranteed.",
        },
    )
    counts = client.get("/stats", headers=_auth()).get_json()
    assert counts["failed"] == 1
    assert counts["blocked"] == 1
    listed = client.get("/results?status=failed", headers=_auth()).get_json()
    assert listed["total"] == 1


def test_history_search_uses_filename_not_document_body(client):
    data = {"file": (io.BytesIO(b"hello file"), "quarterly-note.txt")}
    created = client.post("/scan/file", data=data, headers=_auth(), content_type="multipart/form-data")
    assert created.status_code == 200
    found = client.get("/results?q=quarterly-note", headers=_auth())
    assert found.get_json()["total"] == 1
    hidden = client.get(f"/results?q={SECRET_DOCUMENT}", headers=_auth())
    assert hidden.get_json()["total"] == 0


def test_list_rejects_unknown_filter_without_echoing_it(client):
    res = client.get("/results?decision=%3Cscript%3Ealert(1)%3C/script%3E", headers=_auth())
    assert res.status_code == 400
    assert res.get_json()["code"] == "invalid_filter"
    assert "<script>" not in res.get_data(as_text=True)


def test_stats_and_research_require_api_key(client):
    assert client.get("/stats").status_code == 401
    assert client.get("/results").status_code == 401
    assert client.get("/research/comparison").status_code == 401


def test_meta_is_public_and_omits_the_api_key(client):
    res = client.get("/meta")
    assert res.status_code == 200
    body = res.get_json()
    assert "weighted" in body["strategies"]
    assert body["api_key_configured"] is True
    assert API_KEY not in json.dumps(body)


def test_research_comparison_strips_local_paths(client):
    res = client.get("/research/comparison", headers=_auth())
    assert res.status_code == 200
    body = res.get_json()
    dumped = json.dumps(body)
    assert "not guaranteed" in body["disclaimer"].lower()
    assert "joblib" not in dumped
    assert "huggingface" not in dumped.lower()
    assert "TARANJIT" not in dumped
    assert "artifact" not in dumped
    assert "C:" not in dumped
    assert "\\" not in dumped


def test_local_origin_cors_and_preflight(client):
    health = client.get("/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert health.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5173"
    foreign = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in foreign.headers
    preflight = client.open(
        "/stats",
        method="OPTIONS",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-API-Key",
        },
    )
    assert preflight.status_code == 204
    assert preflight.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"


def test_bearer_token_accepted(client):
    res = client.post(
        "/scan/text",
        json={"text": "hello world"},
        headers={"Authorization": f"Bearer {API_KEY}"},
    )
    assert res.status_code == 200
