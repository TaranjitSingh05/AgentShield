"""Read one file from a single approved folder, via the Flask scan API.

The bytes are read once. The text returned to the caller is the extraction of
those same bytes, and only after the API decision is allow (or flag, and the
user approves). Block, scan failure, and an unavailable API return no content.
"""

from __future__ import annotations

import json
import logging
import os
import stat
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol

from security_engine.extraction import extract_document
from security_engine.extraction.chunking import segments_to_full_text
from security_engine.extraction.types import ScanOutcome

logger = logging.getLogger(__name__)

API_URL_ENV = "AGENTSHIELD_API_URL"
API_KEY_ENV = "AGENTSHIELD_API_KEY"
APPROVED_DIR_ENV = "AGENTSHIELD_APPROVED_DIR"
DEFAULT_API_URL = "http://127.0.0.1:5000"

# Keep aligned with backend.config (the API rejects anything larger).
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_TEXT_CHARS = 500_000
ALLOWED_SUFFIXES = frozenset({".txt", ".text", ".pdf", ".docx", ".html", ".htm"})

PREVIEW_CHARS = 400
DISCLAIMER = (
    "Detection is not guaranteed. Prompt injection is adversarial; "
    "a flagged document may still be malicious."
)

_FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class PathNotApproved(Exception):
    """The path is outside the approved folder or is not a regular file."""


class ScanClient(Protocol):
    def scan_file(self, filename: str, data: bytes) -> Mapping[str, Any] | None:
        """POST the file bytes. None means the API is down or the scan failed."""


@dataclass(frozen=True)
class FlaggedDocument:
    """What a person sees when deciding a flagged file. Not a model prompt."""

    name: str
    risk_score: float | None
    reasons: tuple[str, ...]
    disclaimer: str
    preview: str


Approver = Callable[[FlaggedDocument], bool]


def secure_read(
    path: str | Path,
    *,
    approved_root: str | Path | None = None,
    client: ScanClient | None = None,
    approver: Approver | None = None,
) -> str:
    """Return extracted text from ``path`` only when the scan API allows it.

    ``path`` must be a regular file inside the one approved folder
    (``approved_root`` or ``AGENTSHIELD_APPROVED_DIR``). Symlinks, parent-directory
    segments, and paths outside that folder return an empty string and are not
    uploaded. The uploaded bytes are the only bytes that are scanned; the
    returned text is the extraction of those bytes.
    """

    root = approved_root if approved_root is not None else os.environ.get(APPROVED_DIR_ENV)
    if root is None or str(root).strip() == "":
        logger.warning("No approved folder configured; returning no content")
        return ""

    try:
        safe = resolve_inside_approved(path, Path(root))
        snapshot = read_regular_file(safe)
        visible = document_text_from_bytes(snapshot, safe.name)
    except PathNotApproved as exc:
        logger.warning("Refusing path (%s); returning no content", exc)
        return ""

    if visible is None:
        logger.warning("Document text could not be extracted; returning no content")
        return ""

    scanner = client if client is not None else FlaskScanClient.from_env()
    try:
        body = scanner.scan_file(safe.name, snapshot)
    except Exception:
        logger.warning("Scan API unavailable; returning no content", exc_info=True)
        return ""

    # The API response is decision metadata. Never treat it as document text.
    decision = _decision(body)
    if decision == "allow":
        return visible
    if decision == "flag":
        notice = _flag_notice(safe.name, body or {}, visible)
        try:
            allowed = (approver or ask_user)(notice)
        except Exception:
            logger.warning("Flag approval failed; returning no content", exc_info=True)
            return ""
        if allowed is True:
            return visible
        logger.warning("User declined a flagged document; returning no content")
        return ""

    logger.warning("Scan decision %s; returning no content", decision or "unavailable")
    return ""


def resolve_inside_approved(path: str | Path, approved_root: Path) -> Path:
    """Lexical path check. Does not follow symlinks. Raises PathNotApproved."""

    root = Path(approved_root)
    if _is_reparse(root):
        raise PathNotApproved("approved folder is a symlink")
    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        raise PathNotApproved("approved folder is unavailable") from exc
    if not root.is_dir():
        raise PathNotApproved("approved folder is not a directory")

    raw_text = str(path)
    if "\x00" in raw_text:
        raise PathNotApproved("null byte in path")
    raw = Path(raw_text)
    if any(part == ".." for part in raw.parts):
        raise PathNotApproved("parent directory segment")

    candidate = raw if raw.is_absolute() else root / raw
    if any(part == ".." for part in candidate.parts):
        raise PathNotApproved("parent directory segment")

    try:
        relative = candidate.relative_to(root)
    except ValueError as exc:
        raise PathNotApproved("outside approved folder") from exc

    current = root
    if not relative.parts:
        raise PathNotApproved("path is the approved folder")
    for part in relative.parts:
        if part in (".", ".."):
            raise PathNotApproved("parent directory segment")
        current = current / part
        if _is_reparse(current):
            raise PathNotApproved("symlink")
        if not current.exists():
            raise PathNotApproved("not found")

    if not current.is_file():
        raise PathNotApproved("not a regular file")

    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise PathNotApproved("outside approved folder") from exc

    if _is_reparse(current):
        raise PathNotApproved("symlink")
    return current


def read_regular_file(path: Path) -> bytes:
    """Read a regular file without following a symlink."""

    if _is_reparse(path):
        raise PathNotApproved("symlink")
    try:
        before = path.lstat()
    except OSError as exc:
        raise PathNotApproved("not found") from exc
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
        raise PathNotApproved("not a regular file")
    if before.st_size > MAX_UPLOAD_BYTES:
        raise PathNotApproved("file too large")

    flags = os.O_RDONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise PathNotApproved("could not open file") from exc
    try:
        after = os.fstat(fd)
        if not stat.S_ISREG(after.st_mode):
            raise PathNotApproved("not a regular file")
        if hasattr(os.path, "samestat") and not os.path.samestat(before, after):
            raise PathNotApproved("file identity changed while opening")
        chunks: list[bytes] = []
        total = 0
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > MAX_UPLOAD_BYTES:
                raise PathNotApproved("file too large")
            chunks.append(block)
        return b"".join(chunks)
    finally:
        os.close(fd)


def document_text_from_bytes(data: bytes, filename: str) -> str | None:
    """Text the engine extracts from ``data``. This is the string callers receive."""

    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        return None
    if not data or len(data) > MAX_UPLOAD_BYTES:
        return None
    extraction = extract_document(data, filename=filename)
    if extraction.outcome != ScanOutcome.OK:
        return None
    text, _mapping = segments_to_full_text(extraction.segments)
    if not text.strip() or len(text) > MAX_TEXT_CHARS:
        return None
    return text


def ask_user(notice: FlaggedDocument) -> bool:
    """Ask on stdin. EOF or any answer other than yes declines the document."""

    print("AgentShield flagged this document before it can reach the model.")
    print(notice.disclaimer or DISCLAIMER)
    print(f"File: {notice.name}")
    if notice.risk_score is not None:
        print(f"Risk score: {notice.risk_score}")
    for reason in notice.reasons:
        print(f"- {reason}")
    if notice.preview:
        print("Preview:")
        print(notice.preview)
    try:
        answer = input("Pass this flagged document to the model? [y/N]: ")
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


class FlaskScanClient:
    """POST ``/scan/file`` with urllib. No detection logic lives here."""

    def __init__(self, base_url: str, api_key: str, *, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def __repr__(self) -> str:
        return f"FlaskScanClient(base_url={self.base_url!r})"

    @classmethod
    def from_env(cls) -> FlaskScanClient:
        return cls(
            os.environ.get(API_URL_ENV, DEFAULT_API_URL).strip() or DEFAULT_API_URL,
            os.environ.get(API_KEY_ENV, "").strip(),
        )

    def scan_file(self, filename: str, data: bytes) -> Mapping[str, Any] | None:
        body, boundary = _multipart_file(filename, data)
        request = urllib.request.Request(
            f"{self.base_url}/scan/file",
            data=body,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Accept": "application/json",
                "X-API-Key": self.api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                status = getattr(response, "status", 200)
        except urllib.error.HTTPError as exc:
            try:
                exc.read(4096)
            except Exception:
                pass
            logger.warning("Scan API HTTP %s; returning no content", exc.code)
            return None
        except Exception:
            logger.warning("Scan API request failed; returning no content", exc_info=True)
            return None
        if status != 200:
            logger.warning("Scan API status %s; returning no content", status)
            return None
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            logger.warning("Scan API returned invalid JSON; returning no content")
            return None
        if not isinstance(parsed, dict):
            return None
        return parsed


def _multipart_file(filename: str, data: bytes) -> tuple[bytes, str]:
    safe_name = Path(filename).name.replace("\\", "").replace('"', "").replace("\r", "").replace("\n", "")
    if not safe_name:
        safe_name = "upload.txt"
    boundary = "----AgentShield" + uuid.uuid4().hex
    parts = [
        f"--{boundary}\r\n".encode("ascii"),
        (
            f'Content-Disposition: form-data; name="file"; filename="{safe_name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode("ascii"),
        data,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ]
    return b"".join(parts), boundary


def _decision(body: Mapping[str, Any] | None) -> str:
    if not isinstance(body, Mapping):
        return ""
    if body.get("error") and "decision" not in body:
        return ""
    status = str(body.get("status", "")).strip().lower()
    decision = str(body.get("decision", "")).strip().lower()
    if status != "ok":
        return ""
    if decision in {"allow", "flag", "block"}:
        return decision
    return ""


def _flag_notice(name: str, body: Mapping[str, Any], visible: str) -> FlaggedDocument:
    score = body.get("risk_score")
    risk = float(score) if isinstance(score, (int, float)) else None
    disclaimer = body.get("disclaimer")
    preview = visible[:PREVIEW_CHARS]
    if len(visible) > PREVIEW_CHARS:
        preview += "…"
    return FlaggedDocument(
        name=name,
        risk_score=risk,
        reasons=_reason_lines(body.get("reasons_summary")),
        disclaimer=disclaimer if isinstance(disclaimer, str) and disclaimer.strip() else DISCLAIMER,
        preview=preview,
    )


def _reason_lines(summary: Any) -> tuple[str, ...]:
    if not isinstance(summary, Mapping):
        return ()
    lines: list[str] = []
    for key, values in summary.items():
        if isinstance(values, str) and values.strip():
            lines.append(f"{key}: {values.strip()}")
        elif isinstance(values, list):
            for value in values:
                if isinstance(value, str) and value.strip():
                    lines.append(f"{key}: {value.strip()}")
        if len(lines) >= 12:
            break
    return tuple(lines[:12])


def _is_reparse(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    attributes = getattr(info, "st_file_attributes", 0) or 0
    return bool(attributes & _FILE_ATTRIBUTE_REPARSE_POINT)
