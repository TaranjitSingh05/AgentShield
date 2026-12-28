from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

from security_engine.extraction.chunking import chunk_text
from security_engine.extraction.docx import extract_docx_bytes, extract_docx_path
from security_engine.extraction.html import extract_html_bytes, extract_html_path
from security_engine.extraction.pdf import extract_pdf_bytes, extract_pdf_path
from security_engine.extraction.txt import extract_txt_bytes, extract_txt_path
from security_engine.extraction.types import (
    CouldNotScanReason,
    ExtractionResult,
    ScanOutcome,
    could_not_scan,
)

DEFAULT_MAX_BYTES = 25 * 1024 * 1024
DEFAULT_CHUNK_SIZE = 4_000
DEFAULT_CHUNK_OVERLAP = 400

_FORMAT_SUFFIXES = {
    ".txt": "txt",
    ".text": "txt",
    ".pdf": "pdf",
    ".docx": "docx",
    ".html": "html",
    ".htm": "html",
}


def extract_document(
    source: Path | bytes | BinaryIO,
    *,
    filename: str | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> ExtractionResult:
    """Extract text from PDF, TXT, DOCX, or HTML with chunking and fail-closed error handling."""
    data, name = _read_source(source, filename)

    if len(data) == 0:
        fmt = _guess_format(name)
        return could_not_scan(CouldNotScanReason.EMPTY, format=fmt)

    if len(data) > max_bytes:
        fmt = _guess_format(name)
        return could_not_scan(
            CouldNotScanReason.OVERSIZED,
            format=fmt,
            detail=f"File size {len(data)} exceeds limit {max_bytes}.",
        )

    fmt = _guess_format(name)
    if fmt is None:
        return could_not_scan(
            CouldNotScanReason.UNSUPPORTED_FORMAT,
            detail=f"Unsupported file extension for {name!r}.",
        )

    if fmt == "txt":
        result = extract_txt_bytes(data)
    elif fmt == "pdf":
        result = extract_pdf_bytes(data)
    elif fmt == "docx":
        result = extract_docx_bytes(data)
    elif fmt == "html":
        result = extract_html_bytes(data)
    else:
        return could_not_scan(CouldNotScanReason.UNSUPPORTED_FORMAT, format=fmt)

    if result.outcome != ScanOutcome.OK:
        return result

    result.chunks = chunk_text(
        result.segments,
        chunk_size=chunk_size,
        overlap=chunk_overlap,
    )
    if not result.chunks and not any(s.text.strip() for s in result.segments):
        return could_not_scan(
            CouldNotScanReason.EMPTY,
            format=result.format,
            metadata=result.metadata,
        )
    return result


def extract_document_path(
    path: Path | str,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> ExtractionResult:
    path = Path(path)
    return extract_document(
        path.read_bytes(),
        filename=path.name,
        max_bytes=max_bytes,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def _read_source(
    source: Path | bytes | BinaryIO,
    filename: str | None,
) -> tuple[bytes, str | None]:
    if isinstance(source, Path):
        return source.read_bytes(), filename or source.name
    if isinstance(source, bytes):
        return source, filename
    data = source.read()
    return data, filename


def _guess_format(name: str | None) -> str | None:
    if not name:
        return None
    suffix = Path(name).suffix.lower()
    return _FORMAT_SUFFIXES.get(suffix)


__all__ = [
    "DEFAULT_CHUNK_OVERLAP",
    "DEFAULT_CHUNK_SIZE",
    "DEFAULT_MAX_BYTES",
    "CouldNotScanReason",
    "ExtractionResult",
    "ScanOutcome",
    "extract_docx_bytes",
    "extract_docx_path",
    "extract_html_bytes",
    "extract_html_path",
    "extract_document",
    "extract_document_path",
    "extract_pdf_bytes",
    "extract_pdf_path",
    "extract_txt_bytes",
    "extract_txt_path",
]