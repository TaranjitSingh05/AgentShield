from __future__ import annotations

from pathlib import Path

from security_engine.extraction.types import (
    CouldNotScanReason,
    DocumentLocation,
    ExtractionResult,
    ScanOutcome,
    TextSegment,
    could_not_scan,
)


def extract_txt_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="txt")

    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")

    if not text.strip():
        return could_not_scan(CouldNotScanReason.EMPTY, format="txt")

    segments = _segments_with_lines(text)
    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="txt",
        segments=segments,
        metadata={"encoding": "utf-8"},
    )


def extract_txt_path(path: Path) -> ExtractionResult:
    data = path.read_bytes()
    result = extract_txt_bytes(data)
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _segments_with_lines(text: str) -> list[TextSegment]:
    lines = text.splitlines(keepends=True)
    segments: list[TextSegment] = []
    byte_offset = 0
    for i, line in enumerate(lines, start=1):
        if not line.strip():
            byte_offset += len(line.encode("utf-8", errors="replace"))
            continue
        segments.append(
            TextSegment(
                text=line,
                location=DocumentLocation(
                    format="txt",
                    line_start=i,
                    line_end=i,
                    byte_start=byte_offset,
                    byte_end=byte_offset + len(line.encode("utf-8", errors="replace")),
                ),
            )
        )
        byte_offset += len(line.encode("utf-8", errors="replace"))
    if not segments:
        segments.append(
            TextSegment(
                text=text,
                location=DocumentLocation(format="txt", line_start=1, line_end=1),
            )
        )
    return segments