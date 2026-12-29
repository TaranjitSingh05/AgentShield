from __future__ import annotations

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

_CONTROL_WORD = re.compile(r"\\[a-zA-Z]+\d* ?")


def extract_rtf_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="rtf")
    if not data.lstrip().startswith(b"{\\rtf"):
        return could_not_scan(
            CouldNotScanReason.CORRUPTED,
            format="rtf",
            detail="Missing RTF header.",
        )
    try:
        raw = data.decode("latin-1")
    except UnicodeDecodeError:
        raw = data.decode("latin-1", errors="replace")

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    visible_parts, hidden_parts = _split_rtf_visible_hidden(raw)

    append_visible(segments, visible_parts, fmt="rtf", extra={"kind": "body"})
    for chunk in hidden_parts:
        append_hidden(
            segments,
            warnings,
            chunk,
            fmt="rtf",
            kind="hidden_content",
            signal=VisibilitySignalKind.HIDDEN_CONTENT,
        )

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="rtf")

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="rtf",
        segments=segments,
        warnings=warnings,
    )


def extract_rtf_path(path: Path) -> ExtractionResult:
    result = extract_rtf_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _split_rtf_visible_hidden(raw: str) -> tuple[str, list[str]]:
    """Split on \\v / \\v0 toggles (common hidden-text marker in RTF)."""

    visible: list[str] = []
    hidden: list[str] = []
    hidden_mode = False
    buf: list[str] = []
    i = 0
    while i < len(raw):
        if raw.startswith("\\v0", i):
            if hidden_mode:
                hidden.append(_rtf_plain("".join(buf)))
                buf.clear()
                hidden_mode = False
            i += 3
            continue
        if raw.startswith("\\v", i) and (i + 2 >= len(raw) or not raw[i + 2].isdigit()):
            if not hidden_mode:
                visible.append(_rtf_plain("".join(buf)))
                buf.clear()
                hidden_mode = True
            i += 2
            continue
        buf.append(raw[i])
        i += 1
    tail = _rtf_plain("".join(buf))
    if hidden_mode:
        hidden.append(tail)
    else:
        visible.append(tail)
    return " ".join(v for v in visible if v.strip()), [h for h in hidden if h.strip()]


def _rtf_plain(fragment: str) -> str:
    text = _CONTROL_WORD.sub("", fragment)
    text = text.replace("{", "").replace("}", "")
    text = text.replace("\\par", "\n").replace("\\line", "\n").replace("\\tab", "\t")
    text = text.replace("\\'", "")
    return " ".join(text.split())