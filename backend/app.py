from __future__ import annotations

import hmac
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Callable

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from backend.attention import attention_snapshot, review_targets_for_item, reviewable_targets
from backend.config import (
    ALLOWED_SUFFIXES,
    API_KEY_ENV,
    BIND_HOST,
    DEFAULT_PORT,
    MAX_TEXT_CHARS,
    MAX_UPLOAD_BYTES,
    VALID_STRATEGIES,
    default_database_path,
    default_quarantine_path,
    load_api_key,
)
from backend.research_view import comparison_payload
from backend.reviews import VALID_ACTIONS, VALID_KINDS, ReviewStore
from backend.serialize import DISCLAIMER, assert_no_document_text, public_scan_payload
from backend.store import ScanStore, stored_to_response
from backend.watch_store import (
    WatchStore,
    flagged_to_dict,
    folder_to_dict,
    quarantine_to_dict,
)
from backend.watcher import WatcherRuntime
from security_engine.folder_watch.cycle import WatchSettings
from security_engine.scanner import (
    ScanStrategy,
    ScannerConfig,
    default_scanner_config,
    scan_document,
    scan_plain_text,
)

MakeConfig = Callable[[ScanStrategy], ScannerConfig]
_LOCAL_ORIGIN = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")


def create_app(
    *,
    api_key: str | None = None,
    database_path: Path | None = None,
    scan_plain_text_fn: Callable[..., Any] | None = None,
    scan_document_fn: Callable[..., Any] | None = None,
    make_scanner_config: MakeConfig | None = None,
    testing: bool = False,
    research_root: Path | None = None,
    quarantine_path: Path | None = None,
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
    app.config["WATCH_STORE"] = WatchStore(db_path)
    app.config["REVIEW_STORE"] = ReviewStore(db_path)
    app.config["SCAN_PLAIN_TEXT"] = scan_plain_text_fn or scan_plain_text
    app.config["SCAN_DOCUMENT"] = scan_document_fn or scan_document
    app.config["MAKE_SCANNER_CONFIG"] = make_scanner_config or _production_scanner_config
    app.config["RESEARCH_ROOT"] = research_root or Path(__file__).resolve().parents[1]
    if quarantine_path is not None:
        q_path = quarantine_path
    elif testing:
        q_path = Path(db_path).parent / "quarantine"
    else:
        q_path = default_quarantine_path()
    q_path.mkdir(parents=True, exist_ok=True)
    app.config["QUARANTINE_PATH"] = str(q_path)
    watcher = WatcherRuntime(
        scan_store=app.config["SCAN_STORE"],
        watch_store=app.config["WATCH_STORE"],
        quarantine_root=q_path,
        settings=WatchSettings(
            allowed_suffixes=ALLOWED_SUFFIXES,
            max_file_bytes=MAX_UPLOAD_BYTES,
        ),
        scan_document_fn=app.config["SCAN_DOCUMENT"],
        make_scanner_config=app.config["MAKE_SCANNER_CONFIG"],
        poll_interval=2.0,
    )
    app.config["WATCHER"] = watcher

    @app.get("/health")
    def health() -> Response:
        watcher_state = "running" if app.config["WATCHER"].running else "stopped"
        return jsonify(
            {
                "status": "ok",
                "service": "agentshield",
                "bind": BIND_HOST,
                "watcher": watcher_state,
                "disclaimer": (
                    "Detection is not guaranteed. This API only orchestrates security_engine."
                ),
            }
        )

    @app.before_request
    def _require_api_key() -> Response | None:
        origin = request.headers.get("Origin", "")
        if request.method == "OPTIONS" and _LOCAL_ORIGIN.fullmatch(origin):
            return Response(status=204)
        if request.method == "GET" and request.path in {"/health", "/meta"}:
            return None
        expected = app.config["API_KEY"]
        if not expected:
            return _error("Server API key is not configured.", "misconfigured", 500)
        provided = _extract_api_key()
        if not provided or not hmac.compare_digest(provided, expected):
            return _error("Invalid or missing API key.", "unauthorized", 401)
        return None

    @app.after_request
    def _local_cors(response: Response) -> Response:
        origin = request.headers.get("Origin", "")
        if _LOCAL_ORIGIN.fullmatch(origin):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key, Authorization"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, PATCH, OPTIONS"
            response.headers["Vary"] = "Origin"
        return response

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
                "Unsupported file type. Allowed: .txt, .text, .pdf, .docx, .html, .htm.",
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

    @app.get("/meta")
    def meta() -> Response:
        return jsonify(
            {
                "strategies": sorted(VALID_STRATEGIES),
                "allowed_suffixes": sorted(ALLOWED_SUFFIXES),
                "max_text_chars": MAX_TEXT_CHARS,
                "max_upload_bytes": MAX_UPLOAD_BYTES,
                "api_key_configured": bool(app.config["API_KEY"]),
                "disclaimer": DISCLAIMER,
            }
        )

    @app.get("/stats")
    def stats() -> tuple[Response, int]:
        store: ScanStore = app.config["SCAN_STORE"]
        body = store.decision_counts()
        body["disclaimer"] = DISCLAIMER
        return jsonify(body), 200

    @app.get("/results")
    def list_results() -> tuple[Response, int]:
        filters, err = _parse_list_filters()
        if err is not None:
            return err
        store: ScanStore = app.config["SCAN_STORE"]
        rows, total = store.query_summaries(**filters)
        return (
            jsonify(
                {
                    "total": total,
                    "limit": filters["limit"],
                    "offset": filters["offset"],
                    "results": rows,
                }
            ),
            200,
        )

    @app.get("/research/comparison")
    def research_comparison() -> tuple[Response, int]:
        try:
            payload = comparison_payload(app.config["RESEARCH_ROOT"])
            assert_no_document_text(payload)
        except ValueError:
            return _error("Research comparison was withheld.", "research_unavailable", 500)
        return jsonify(payload), 200

    @app.get("/results/<scan_id>")
    def get_result(scan_id: str) -> tuple[Response, int]:
        if not _valid_scan_id(scan_id):
            return _error("Invalid result id.", "invalid_id", 400)
        store: ScanStore = app.config["SCAN_STORE"]
        record = store.get(scan_id)
        if record is None:
            return _error("Scan result not found.", "not_found", 404)
        return jsonify(stored_to_response(record)), 200

    @app.get("/watcher/status")
    def watcher_status() -> tuple[Response, int]:
        runtime: WatcherRuntime = app.config["WATCHER"]
        return jsonify(runtime.status()), 200

    @app.get("/watcher/folders")
    def list_watched_folders() -> tuple[Response, int]:
        store: WatchStore = app.config["WATCH_STORE"]
        return jsonify({"folders": [folder_to_dict(item) for item in store.list_folders()]}), 200

    @app.post("/watcher/folders")
    def add_watched_folder() -> tuple[Response, int]:
        if not request.is_json:
            return _error("JSON body with a path field is required.", "invalid_content_type", 400)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _error("JSON object is required.", "invalid_json", 400)
        raw = body.get("path")
        if not isinstance(raw, str) or not raw.strip():
            return _error("Field 'path' must be a non-empty string.", "invalid_path", 400)
        resolved, err = _validate_watch_folder(raw, Path(app.config["QUARANTINE_PATH"]))
        if err is not None:
            return err
        store: WatchStore = app.config["WATCH_STORE"]
        record = store.add_folder(str(resolved))
        return jsonify(folder_to_dict(record)), 200

    @app.delete("/watcher/folders/<folder_id>")
    def delete_watched_folder(folder_id: str) -> tuple[Response, int]:
        if not _valid_scan_id(folder_id):
            return _error("Invalid folder id.", "invalid_id", 400)
        store: WatchStore = app.config["WATCH_STORE"]
        if not store.delete_folder(folder_id):
            return _error("Watched folder not found.", "not_found", 404)
        return jsonify({"ok": True, "id": folder_id}), 200

    @app.patch("/watcher/folders/<folder_id>")
    def patch_watched_folder(folder_id: str) -> tuple[Response, int]:
        if not _valid_scan_id(folder_id):
            return _error("Invalid folder id.", "invalid_id", 400)
        if not request.is_json:
            return _error("JSON body is required.", "invalid_content_type", 400)
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or "enabled" not in body:
            return _error("Field 'enabled' is required.", "invalid_json", 400)
        if not isinstance(body.get("enabled"), bool):
            return _error("Field 'enabled' must be a boolean.", "invalid_json", 400)
        store: WatchStore = app.config["WATCH_STORE"]
        record = store.set_enabled(folder_id, body["enabled"])
        if record is None:
            return _error("Watched folder not found.", "not_found", 404)
        return jsonify(folder_to_dict(record)), 200

    @app.get("/watcher/flagged")
    def list_flagged() -> tuple[Response, int]:
        store: WatchStore = app.config["WATCH_STORE"]
        return jsonify({"results": [flagged_to_dict(item) for item in store.list_flagged()]}), 200

    @app.get("/watcher/quarantine")
    def list_quarantine() -> tuple[Response, int]:
        store: WatchStore = app.config["WATCH_STORE"]
        return jsonify({"results": [quarantine_to_dict(item) for item in store.list_quarantine()]}), 200

    @app.post("/watcher/quarantine/<item_id>/restore")
    def restore_quarantine(item_id: str) -> tuple[Response, int]:
        if not _valid_scan_id(item_id):
            return _error("Invalid quarantine id.", "invalid_id", 400)
        runtime: WatcherRuntime = app.config["WATCHER"]
        try:
            payload = runtime.restore(item_id)
        except FileNotFoundError:
            return _error("Quarantine item not found.", "not_found", 404)
        except OSError:
            return _error("The file could not be restored.", "restore_failed", 500)
        return jsonify(payload), 200

    @app.get("/attention")
    def get_attention() -> tuple[Response, int]:
        payload = _attention_payload(app)
        assert_no_document_text(payload)
        return jsonify(payload), 200

    @app.post("/attention/review")
    def review_attention_item() -> tuple[Response, int]:
        if not request.is_json:
            return _error("JSON body is required.", "invalid_content_type", 400)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return _error("JSON object is required.", "invalid_json", 400)
        kind = body.get("kind")
        item_id = body.get("id")
        action = body.get("action") or "reviewed"
        if kind not in VALID_KINDS:
            return _error("Field 'kind' must be scan, quarantine, or flagged.", "invalid_kind", 400)
        if not isinstance(item_id, str) or not _valid_scan_id(item_id):
            return _error("Invalid item id.", "invalid_id", 400)
        if action not in VALID_ACTIONS:
            return _error("Field 'action' must be reviewed or dismissed.", "invalid_action", 400)
        reviews: ReviewStore = app.config["REVIEW_STORE"]
        try:
            targets = review_targets_for_item(
                kind=kind,
                item_id=item_id,
                watch_store=app.config["WATCH_STORE"],
                scan_store=app.config["SCAN_STORE"],
            )
        except KeyError:
            return _error("Attention item not found.", "not_found", 404)
        except ValueError:
            return _error("Field 'kind' must be scan, quarantine, or flagged.", "invalid_kind", 400)
        reviews.mark_many(targets, action=action)
        payload = _attention_payload(app)
        payload["reviewed"] = {"kind": kind, "id": item_id, "action": action}
        assert_no_document_text(payload)
        return jsonify(payload), 200

    @app.post("/attention/review-all")
    def review_all_attention() -> tuple[Response, int]:
        action = "reviewed"
        if request.is_json:
            body = request.get_json(silent=True)
            if isinstance(body, dict) and body.get("action"):
                action = body.get("action")
        if action not in VALID_ACTIONS:
            return _error("Field 'action' must be reviewed or dismissed.", "invalid_action", 400)
        snapshot = _attention_payload(app)
        reviews: ReviewStore = app.config["REVIEW_STORE"]
        reviews.mark_many(reviewable_targets(snapshot), action=action)
        payload = _attention_payload(app)
        payload["reviewed"] = {"all": True, "action": action}
        assert_no_document_text(payload)
        return jsonify(payload), 200

    return app


def _attention_payload(app: Flask) -> dict[str, Any]:
    runtime: WatcherRuntime = app.config["WATCHER"]
    return attention_snapshot(
        scan_store=app.config["SCAN_STORE"],
        watch_store=app.config["WATCH_STORE"],
        review_store=app.config["REVIEW_STORE"],
        watcher_error=runtime.last_error,
    )


def _validate_watch_folder(raw: str, quarantine_root: Path) -> tuple[Path | None, tuple[Response, int] | None]:
    candidate = Path(raw.strip())
    try:
        resolved = candidate.resolve()
    except OSError:
        return None, _error("Folder path could not be resolved.", "invalid_path", 400)
    if not resolved.is_dir():
        return None, _error("Path must be an existing folder.", "invalid_path", 400)
    try:
        qroot = quarantine_root.resolve()
    except OSError:
        qroot = quarantine_root
    if _path_inside(resolved, qroot) or _path_inside(qroot, resolved):
        return None, _error("The quarantine folder cannot be watched.", "invalid_path", 400)
    return resolved, None


def _path_inside(inner: Path, outer: Path) -> bool:
    try:
        inner.relative_to(outer)
        return True
    except ValueError:
        return False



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


class _BadFilter(Exception):
    def __init__(self, message: str) -> None:
        self.message = message


def _parse_list_filters() -> tuple[dict[str, Any] | None, tuple[Response, int] | None]:
    try:
        filters = {
            "decision": _one_choice("decision", {"allow", "flag", "block"}),
            "status": _one_choice("status", {"ok", "failed"}),
            "source_type": _one_choice("source_type", {"text", "file", "watcher"}),
            "strategy": _one_choice("strategy", set(VALID_STRATEGIES)),
            "q": _search_text(),
            "limit": _bounded_int("limit", default=50, lower=1, upper=200),
            "offset": _bounded_int("offset", default=0, lower=0, upper=100_000),
        }
    except _BadFilter as exc:
        return None, _error(exc.message, "invalid_filter", 400)
    return filters, None


def _one_choice(name: str, allowed: set[str]) -> str | None:
    raw = request.args.get(name, "", type=str).strip()
    if not raw:
        return None
    if raw not in allowed:
        raise _BadFilter(f"{name} filter is not supported.")
    return raw


def _search_text() -> str | None:
    raw = request.args.get("q", "", type=str).strip()
    if len(raw) > 200:
        raise _BadFilter("Search text is too long.")
    return raw or None


def _bounded_int(name: str, *, default: int, lower: int, upper: int) -> int:
    raw = request.args.get(name, default=None)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise _BadFilter(f"{name} must be an integer.") from None
    if value < lower or value > upper:
        raise _BadFilter(f"{name} is out of range.")
    return value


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
    watcher: WatcherRuntime = app.config["WATCHER"]
    watcher.start()
    port = int(os.environ.get("AGENTSHIELD_PORT", DEFAULT_PORT))
    try:
        app.run(host=BIND_HOST, port=port, debug=False)
    finally:
        watcher.stop()


if __name__ == "__main__":
    main()
