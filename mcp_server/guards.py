"""Pre-scan structural checks for MCP reads (fail closed; no extraction here)."""

from __future__ import annotations

import io
from pathlib import Path

from security_engine.extraction.zip_safe import (
    DEFAULT_MAX_COMPRESSION_RATIO,
    DEFAULT_MAX_UNCOMPRESSED_BYTES,
    DEFAULT_MAX_ZIP_ENTRIES,
    zip_structural_refusal_reason,
)

_DEFAULT_MAX_PDF_PAGES = 2_000
_BINARY_SAMPLE_BYTES = 8192
_BINARY_NON_TEXT_FRACTION = 0.30

_ZIP_SUFFIXES = frozenset({".docx", ".xlsx", ".pptx"})


def sanitize_scan_filename(name: str) -> str:
    """Basename safe for scanners; strips control chars and path segments."""

    base = Path(name).name
    cleaned = "".join(ch for ch in base if ch.isprintable() and ch not in "\r\n\t\x00")
    cleaned = cleaned.strip()
    return (cleaned[:200] if cleaned else "document")


def structural_file_check(
    data: bytes,
    filename: str,
    *,
    max_file_bytes: int,
    max_zip_entries: int = DEFAULT_MAX_ZIP_ENTRIES,
    max_compression_ratio: float = DEFAULT_MAX_COMPRESSION_RATIO,
    max_pdf_pages: int = _DEFAULT_MAX_PDF_PAGES,
) -> str | None:
    """Return a refusal reason, or ``None`` if the payload is structurally acceptable."""

    suffix = Path(filename).suffix.lower()
    if suffix == ".txt" or suffix == ".text":
        reason = _binary_text_reason(data)
        if reason:
            return reason
    elif suffix in _ZIP_SUFFIXES:
        label = suffix.lstrip(".")
        reason = zip_structural_refusal_reason(
            data,
            max_uncompressed=max(max_file_bytes, DEFAULT_MAX_UNCOMPRESSED_BYTES),
            max_entries=max_zip_entries,
            max_ratio=max_compression_ratio,
            archive_label=label,
        )
        if reason:
            return reason
    elif suffix == ".pdf":
        reason = _pdf_reason(data, max_pages=max_pdf_pages)
        if reason:
            return reason
    return None


def cap_tool_result_text(text: str, *, limit: int) -> str:
    """Ensure MCP tool output never exceeds ``limit`` characters."""

    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    suffix = "\n…[truncated by AgentShield MCP guard]"
    keep = max(0, limit - len(suffix))
    return text[:keep] + suffix


def _binary_text_reason(data: bytes) -> str | None:
    if not data:
        return None
    if b"\x00" in data[:_BINARY_SAMPLE_BYTES]:
        return "file looks binary"
    sample = data[:_BINARY_SAMPLE_BYTES]
    non_text = sum(1 for byte in sample if byte < 9 or (13 < byte < 32) or byte > 126)
    if len(sample) > 0 and (non_text / len(sample)) > _BINARY_NON_TEXT_FRACTION:
        return "file looks binary"
    return None


def _pdf_reason(data: bytes, *, max_pages: int) -> str | None:
    try:
        from pypdf import PdfReader
    except ImportError:
        return "pdf validation unavailable"
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        page_count = len(reader.pages)
    except Exception:
        return "pdf structure could not be verified"
    if page_count > max_pages:
        return "pdf page count too large"
    return None