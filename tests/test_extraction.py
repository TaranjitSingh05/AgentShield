from __future__ import annotations

from pathlib import Path

import pytest

from security_engine.extraction import (
    CouldNotScanReason,
    ScanOutcome,
    extract_document,
    extract_document_path,
)
from security_engine.extraction.chunking import chunk_text
from security_engine.extraction.types import DocumentLocation, TextSegment
from tests.conftest import build_docx_bytes


def test_txt_extracts_lines_with_locations(tmp_txt: Path) -> None:
    result = extract_document_path(tmp_txt)
    assert result.outcome == ScanOutcome.OK
    assert result.format == "txt"
    assert any("Hello" in s.text for s in result.segments)
    loc = next(s.location for s in result.segments if "Hello" in s.text)
    assert loc.format == "txt"
    assert loc.line_start == 1
    assert result.chunks
    assert all(c.locations for c in result.chunks)


def test_txt_empty_could_not_scan(tmp_path: Path) -> None:
    path = tmp_path / "empty.txt"
    path.write_bytes(b"")
    result = extract_document_path(path)
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.EMPTY
    assert result.chunks == []


def test_oversized_could_not_scan(tmp_path: Path) -> None:
    path = tmp_path / "big.txt"
    path.write_text("x" * 500)
    result = extract_document(path.read_bytes(), filename="big.txt", max_bytes=100)
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.OVERSIZED


def test_unsupported_format() -> None:
    result = extract_document(b"data", filename="file.xyz")
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.UNSUPPORTED_FORMAT


def test_pdf_metadata_and_annotation(tmp_pdf_with_text: Path) -> None:
    result = extract_document_path(tmp_pdf_with_text)
    assert result.outcome == ScanOutcome.OK
    assert result.metadata.get("Title") == "Fixture PDF"
    assert any(s.location.page_number == 1 for s in result.segments)
    assert any("Visible PDF" in s.text for s in result.segments)


def test_pdf_blank_image_only(tmp_blank_pdf: Path) -> None:
    result = extract_document_path(tmp_blank_pdf)
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.IMAGE_ONLY


def test_pdf_encrypted_could_not_scan(tmp_encrypted_pdf: Path) -> None:
    result = extract_document_path(tmp_encrypted_pdf)
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.ENCRYPTED


def test_pdf_corrupted_could_not_scan() -> None:
    result = extract_document(b"%PDF-1.4\ntrailer<<<", filename="bad.pdf")
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.CORRUPTED


def test_docx_comprehensive_parts(tmp_path: Path) -> None:
    data = build_docx_bytes(
        body_paragraphs=["Body text here."],
        header_text="Header line",
        footer_text="Footer line",
        footnote_text="Footnote content",
        comment_text="Reviewer comment",
        hidden_text="Hidden payload",
        table_rows=[["A1", "B1"], ["A2", "B2"]],
        title="Scan me",
    )
    path = tmp_path / "full.docx"
    path.write_bytes(data)
    result = extract_document_path(path)
    assert result.outcome == ScanOutcome.OK
    blob = "\n".join(s.text for s in result.segments)
    assert "Body text here." in blob
    assert "Header line" in blob
    assert "Footer line" in blob
    assert "Footnote content" in blob
    assert "Reviewer comment" in blob
    assert "Hidden payload" in blob
    assert "A1" in blob and "B2" in blob
    assert any("core:title" in s.text for s in result.segments)
    assert any(w.kind.value == "hidden_docx_run" for w in result.warnings)


def test_docx_empty_could_not_scan() -> None:
    data = build_docx_bytes(body_paragraphs=["   ", "\n"], include_metadata=False)
    result = extract_document(data, filename="empty.docx")
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.EMPTY


def test_docx_corrupted_could_not_scan() -> None:
    result = extract_document(b"PK not zip", filename="broken.docx")
    assert result.outcome == ScanOutcome.COULD_NOT_SCAN
    assert result.reason == CouldNotScanReason.CORRUPTED


def test_chunk_overlap_preserves_locations() -> None:
    segments = [
        TextSegment(
            text="a" * 3000,
            location=DocumentLocation(format="txt", line_start=1, line_end=1),
        ),
        TextSegment(
            text="b" * 3000,
            location=DocumentLocation(format="txt", line_start=2, line_end=2),
        ),
    ]
    chunks = chunk_text(segments, chunk_size=4000, overlap=500)
    assert len(chunks) >= 2
    assert chunks[0].global_char_end > chunks[1].global_char_start
    assert chunks[0].locations[0].line_start == 1


def test_never_reports_safe_on_failure() -> None:
    for payload, name in [
        (b"", "e.txt"),
        (b"not pdf", "e.pdf"),
    ]:
        result = extract_document(payload, filename=name)
        assert result.outcome == ScanOutcome.COULD_NOT_SCAN
        assert result.outcome.value != "safe"