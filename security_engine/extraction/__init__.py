from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

from security_engine.extraction.chunking import chunk_text
from security_engine.extraction.csv import extract_csv_bytes, extract_csv_path
from security_engine.extraction.docx import extract_docx_bytes, extract_docx_path
from security_engine.extraction.eml import extract_eml_bytes, extract_eml_path
from security_engine.extraction.formats import ALLOWED_SUFFIXES, FORMAT_SUFFIXES
from security_engine.extraction.html import extract_html_bytes, extract_html_path
from security_engine.extraction.json_fmt import extract_json_bytes, extract_json_path
from security_engine.extraction.markdown import extract_markdown_bytes, extract_markdown_path
from security_engine.extraction.pdf import extract_pdf_bytes, extract_pdf_path
from security_engine.extraction.pptx import extract_pptx_bytes, extract_pptx_path
from security_engine.extraction.rtf import extract_rtf_bytes, extract_rtf_path
from security_engine.extraction.txt import extract_txt_bytes, extract_txt_path
from security_engine.extraction.types import (
    CouldNotScanReason,
    ExtractionResult,
    ScanOutcome,
    could_not_scan,
)
from security_engine.extraction.xlsx import extract_xlsx_bytes, extract_xlsx_path

DEFAULT_MAX_BYTES = 25 * 1024 * 1024
DEFAULT_CHUNK_SIZE = 4_000
DEFAULT_CHUNK_OVERLAP = 400

# OCR for image-only PDFs is optional and off by default (no runtime dependency).
DEFAULT_ENABLE_OCR = False

_FORMAT_SUFFIXES = FORMAT_SUFFIXES


def extract_document(
    source: Path | bytes | BinaryIO,
    *,
    filename: str | None = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    enable_ocr: bool = DEFAULT_ENABLE_OCR,
) -> ExtractionResult:
    """Extract text from supported documents with chunking and fail-closed error handling."""
    del enable_ocr  # reserved; no OCR dependency in default builds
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
    elif fmt == "md":
        result = extract_markdown_bytes(data)
    elif fmt == "eml":
        result = extract_eml_bytes(data)
    elif fmt == "xlsx":
        result = extract_xlsx_bytes(data)
    elif fmt == "csv":
        result = extract_csv_bytes(data)
    elif fmt == "pptx":
        result = extract_pptx_bytes(data)
    elif fmt == "rtf":
        result = extract_rtf_bytes(data)
    elif fmt == "json":
        result = extract_json_bytes(data)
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
    enable_ocr: bool = DEFAULT_ENABLE_OCR,
) -> ExtractionResult:
    path = Path(path)
    return extract_document(
        path.read_bytes(),
        filename=path.name,
        max_bytes=max_bytes,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        enable_ocr=enable_ocr,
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
    "ALLOWED_SUFFIXES",
    "DEFAULT_CHUNK_OVERLAP",
    "DEFAULT_CHUNK_SIZE",
    "DEFAULT_ENABLE_OCR",
    "DEFAULT_MAX_BYTES",
    "FORMAT_SUFFIXES",
    "CouldNotScanReason",
    "ExtractionResult",
    "ScanOutcome",
    "extract_csv_bytes",
    "extract_csv_path",
    "extract_docx_bytes",
    "extract_docx_path",
    "extract_eml_bytes",
    "extract_eml_path",
    "extract_html_bytes",
    "extract_html_path",
    "extract_json_bytes",
    "extract_json_path",
    "extract_markdown_bytes",
    "extract_markdown_path",
    "extract_document",
    "extract_document_path",
    "extract_pdf_bytes",
    "extract_pdf_path",
    "extract_pptx_bytes",
    "extract_pptx_path",
    "extract_rtf_bytes",
    "extract_rtf_path",
    "extract_txt_bytes",
    "extract_txt_path",
    "extract_xlsx_bytes",
    "extract_xlsx_path",
]