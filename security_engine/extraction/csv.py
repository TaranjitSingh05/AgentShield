from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from security_engine.extraction.segment_helpers import append_hidden, append_visible
from security_engine.extraction.types import (
    CouldNotScanReason,
    ExtractionResult,
    ScanOutcome,
    TextSegment,
    VisibilitySignalKind,
    VisibilityWarning,
    could_not_scan,
)

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")


def extract_csv_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="csv")
    text = _decode_text(data)
    if not text.strip():
        return could_not_scan(CouldNotScanReason.EMPTY, format="csv")

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []

    comment_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            comment_lines.append(stripped.lstrip("#").strip())

    for comment in comment_lines:
        append_hidden(
            segments,
            warnings,
            comment,
            fmt="csv",
            kind="comment",
            signal=VisibilitySignalKind.COMMENT,
        )

    try:
        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
    except csv.Error as exc:
        return could_not_scan(CouldNotScanReason.CORRUPTED, format="csv", detail=str(exc))

    for row_index, row in enumerate(rows, start=1):
        if not any(cell.strip() for cell in row):
            continue
        hidden_row = _is_hidden_row_heuristic(row)
        cells = [c for c in row if c.strip()]
        row_text = "\t".join(cells)
        if hidden_row:
            append_hidden(
                segments,
                warnings,
                row_text,
                fmt="csv",
                kind="hidden_row",
                signal=VisibilitySignalKind.HIDDEN_CONTENT,
                extra={"row": row_index},
            )
            continue
        append_visible(
            segments,
            row_text,
            fmt="csv",
            extra={"kind": "row", "row": row_index},
        )
        for cell_index, cell in enumerate(row, start=1):
            zw = _ZERO_WIDTH_RE.findall(cell)
            if zw:
                append_hidden(
                    segments,
                    warnings,
                    cell,
                    fmt="csv",
                    kind="invisible_text",
                    signal=VisibilitySignalKind.INVISIBLE_TEXT,
                    extra={"row": row_index, "col": cell_index},
                )

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="csv")

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="csv",
        segments=segments,
        warnings=warnings,
    )


def extract_csv_path(path: Path) -> ExtractionResult:
    result = extract_csv_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _is_hidden_row_heuristic(row: list[str]) -> bool:
    if not row:
        return False
    first = row[0].strip()
    if first:
        return False
    return any(cell.strip() for cell in row[1:])


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")