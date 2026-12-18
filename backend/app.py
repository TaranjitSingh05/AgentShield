from __future__ import annotations

import hmac
import os
import tempfile
from pathlib import Path
from typing import Any, Callable

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from backend.config import (
    ALLOWED_SUFFIXES,
    API_KEY_ENV,
    BIND_HOST,
    DEFAULT_PORT,
    MAX_TEXT_CHARS,
    MAX_UPLOAD_BYTES,
    VALID_STRATEGIES,
    default_database_path,
    load_api_key,
)
from backend.serialize import assert_no_document_text, public_scan_payload
from backend.store import ScanStore, stored_to_response
from security_engine.scanner import (
    ScanStrategy,
    ScannerConfig,
    default_scanner_config,
    scan_document,
    scan_plain_text,
)

MakeConfig = Callable[[ScanStrategy], ScannerConfig]


def create_app(
    *,
    api_key: str | None = None,
    database_path: Path | None = None,
    scan_plain_text_fn: Callable[..., Any] | None = None,
    scan_document_fn: Callable[..., Any] | None = None,
    make_scanner_config: MakeConfig | None = None,
    testing: bool = False,
) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    app.config["TESTING"] = testing
    key = api_key if api_key is not None else load_api_key(required=not testing)
    if testing and not key:
        key = "test-api-key"
    app.config["API_KEY"] = key
    db_path = database_path or default_database_path()
    app.config["DATABASE_PATH"] = str(db_path)
    app.config["SCAN_STORE"] = ScanStore(db_path)
    app.config["SCAN_PLAIN_TEXT"] = scan_plain_text_fn or scan_plain_text
    app.config["SCAN_DOCUMENT"] = scan_document_fn or scan_document
    app.config["MAKE_SCANNER_CONFIG"] = make_scanner_config or _production_scanner_config

    @app.get("/health")
    def health() -> Response:
        return jsonify(
            {
                "status": "ok",
                "service": "agentshield",
                "bind": BIND_HOST,
                "disclaimer": (
                    "Detection is not guaranteed. This API only orchestrates security_engine."
                ),
            }
        )

    @app.before_request
    def _require_api_key() -> Response | None:
        if request.path == "/health" and request.method == "GET":
            return None
        expected = app.config["API_KEY"]
        if not expected:
            return _error("Server API key is not configured.", "misconfigured", 500)
        provided = _extract_api_key()
        if not provided or not hmac.compare_digest(provided, expected):
            return _error("Invalid or missing API key.", "unauthorized", 401)
        return None

    @app.errorhandler(RequestEntityTooLarge)
    def _too_large(_exc: RequestEntityTooLarge) -> tuple[Response, int]:
        return _error("Upload exceeds the file size limit.", "file_too_large", 413)

    @app.post("/scan/text")
    def scan_text_route() -> tuple[Response, int]:
        if not request.is_json:
            return _error("JSON body with a text field is required.", "invalid_content_type", 400)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _error("JSON object is required.", "invalid_json", 400)
        text = body.get("text")
        if not isinstance(text, str):
            return _error("Field 'text' must be a string.", "invalid_text", 400)
        if not text.strip():
            return _error("Field 'text' must not be empty.", "empty_text", 400)
        if len(text) > MAX_TEXT_CHARS:
            return _error(
                f"Text exceeds the {MAX_TEXT_CHARS} character limit.",
                "text_too_large",
                413,
            )
        strategy, err = _parse_strategy(body.get("strategy"))
        if err is not None:
            return err
        try:
            config = app.config["MAKE_SCANNER_CONFIG"](strategy)
            result = app.config["SCAN_PLAIN_TEXT"](text, config=config)
        except Exception:
            return _error("Scan failed; document was not allowed.", "scan_failed", 500)
        return _persist_and_respond(app, source_type="text", filename=None, result=result)

    @app.post("/scan/file")
    def scan_file_route() -> tuple[Response, int]:
        upload = request.files.get("file")
        if upload is None:
            return _error("Multipart field 'file' is required.", "missing_file", 400)
        original_name = upload.filename or ""
        suffix = Path(original_name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            return _error(
                "Unsupported file type. Allowed: .txt, .text, .pdf, .docx.",
                "unsupported_format",
                400,
            )
        safe_name = secure_filename(original_name) or f"upload{suffix}"
        strategy_raw = request.form.get("strategy")
        strategy, err = _parse_strategy(strategy_raw)
        if err is not None:
            return err

        tmp_path: str | None = None
        try:
            tmp_path = _write_temp_upload(upload.stream, suffix)
            config = app.config["MAKE_SCANNER_CONFIG"](strategy)
            result = app.config["SCAN_DOCUMENT"](
                Path(tmp_path),
                filename=safe_name,
                config=config,
            )
        except _EmptyUpload:
            return _error("Uploaded file is empty.", "empty_file", 400)
        except _UploadTooLarge:
            return _error("Upload exceeds the file size limit.", "file_too_large", 413)
        except Exception:
            return _error("Scan failed; document was not allowed.", "scan_failed", 500)
        finally:
            if tmp_path:
                Path(tmp_path).unlink(missing_ok=True)

        return _persist_and_respond(app, source_type="file", filename=safe_name, result=result)

    @app.get("/results/<scan_id>")
    def get_result(scan_id: str) -> tuple[Response, int]:
        if not _valid_scan_id(scan_id):
            return _error("Invalid result id.", "invalid_id", 400)
        store: ScanStore = app.config["SCAN_STORE"]
        record = store.get(scan_id)
        if record is None:
            return _error("Scan result not found.", "not_found", 404)
        return jsonify(stored_to_response(record)), 200

    return app


def _production_scanner_config(strategy: ScanStrategy) -> ScannerConfig:
    config = default_scanner_config()
    config.strategy = strategy
    return config


def _parse_strategy(raw: Any) -> tuple[ScanStrategy, tuple[Response, int] | None]:
    if raw is None or raw == "":
        return ScanStrategy.WEIGHTED, None
    if not isinstance(raw, str) or raw not in VALID_STRATEGIES:
        return ScanStrategy.WEIGHTED, _error(
            "strategy must be 'weighted' or 'either_confident'.",
            "invalid_strategy",
            400,
        )
    return ScanStrategy(raw), None


def _persist_and_respond(
    app: Flask,
    *,
    source_type: str,
    filename: str | None,
    result: Any,
) -> tuple[Response, int]:
    payload = public_scan_payload(result)
    assert_no_document_text(payload)
    store: ScanStore = app.config["SCAN_STORE"]
    record = store.insert(source_type=source_type, filename=filename, payload=payload)
    return jsonify(stored_to_response(record)), 200


def _extract_api_key() -> str:
    header = request.headers.get("X-API-Key", "").strip()
    if header:
        return header
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


def _error(message: str, code: str, status: int) -> tuple[Response, int]:
    return jsonify({"error": message, "code": code}), status


def _valid_scan_id(scan_id: str) -> bool:
    if len(scan_id) > 64 or len(scan_id) < 8:
        return False
    allowed = set("abcdefABCDEF0123456789-")
    return all(ch in allowed for ch in scan_id)


class _UploadTooLarge(Exception):
    pass


class _EmptyUpload(Exception):
    pass


def _write_temp_upload(stream: Any, suffix: str) -> str:
    fd, tmp_path = tempfile.mkstemp(prefix="agentshield_", suffix=suffix)
    written = 0
    try:
        with os.fdopen(fd, "wb") as handle:
            fd = -1
            while True:
                chunk = stream.read(64 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise _UploadTooLarge()
                handle.write(chunk)
        if written == 0:
            raise _EmptyUpload()
        return tmp_path
    except BaseException:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        Path(tmp_path).unlink(missing_ok=True)
        raise


def main() -> None:
    from project_env import load_project_env

    load_project_env()
    try:
        load_api_key(required=True)
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
    app = create_app()
    port = int(os.environ.get("AGENTSHIELD_PORT", DEFAULT_PORT))
    app.run(host=BIND_HOST, port=port, debug=False)


if __name__ == "__main__":
    main()
