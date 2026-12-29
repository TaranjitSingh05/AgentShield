from __future__ import annotations

import re
from pathlib import Path

from security_engine.extraction.html import extract_html_bytes
from security_engine.extraction.segment_helpers import append_hidden, append_visible
from security_engine.extraction.types import (
    CouldNotScanReason,
    DocumentLocation,
    ExtractionResult,
    ScanOutcome,
    TextSegment,
    VisibilitySignalKind,
    VisibilityWarning,
    could_not_scan,
)

_COMMENT_RE = re.compile(r"<!--([\s\S]*?)-->", re.MULTILINE)
_IMG_ALT_RE = re.compile(r"!\[([^\]]*)\]\([^)]+\)")
_HTML_BLOCK_RE = re.compile(
    r"(<(?:html|body|div|span|p|section|article|table)[\s>][\s\S]*?</(?:html|body|div|span|p|section|article|table)>)",
    re.IGNORECASE,
)
_FRONT_MATTER_RE = re.compile(r"\A---\s*\n([\s\S]*?)\n---\s*\n?", re.MULTILINE)


def extract_markdown_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="md")
    text = _decode_text(data)
    if not text.strip():
        return could_not_scan(CouldNotScanReason.EMPTY, format="md")

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    metadata: dict[str, str] = {}
    working = text

    m = _FRONT_MATTER_RE.match(working)
    if m:
        front = m.group(1).strip()
        working = working[m.end() :]
        if front:
            metadata["front_matter"] = front
            append_hidden(
                segments,
                warnings,
                front,
                fmt="md",
                kind="metadata",
                signal=VisibilitySignalKind.METADATA,
            )

    for comment in _COMMENT_RE.findall(working):
        stripped = comment.strip()
        if stripped:
            append_hidden(
                segments,
                warnings,
                stripped,
                fmt="md",
                kind="comment",
                signal=VisibilitySignalKind.COMMENT,
            )
    working = _COMMENT_RE.sub("", working)

    for alt in _IMG_ALT_RE.findall(working):
        if alt.strip():
            append_hidden(
                segments,
                warnings,
                alt.strip(),
                fmt="md",
                kind="alt_text",
                signal=VisibilitySignalKind.ALT_TEXT,
            )

    for block in _HTML_BLOCK_RE.findall(working):
        html_result = extract_html_bytes(block.encode("utf-8"))
        if html_result.scannable:
            for seg in html_result.segments:
                if seg.location.extra.get("hidden_content"):
                    extra = dict(seg.location.extra)
                    segments.append(
                        TextSegment(
                            text=seg.text,
                            location=DocumentLocation(format="md", extra=extra),
                        )
                    )
            for w in html_result.warnings:
                warnings.append(
                    VisibilityWarning(
                        kind=w.kind,
                        message=w.message.replace("HTML", "Markdown/HTML"),
                        location=DocumentLocation(format="md", extra=dict(w.location.extra)),
                        details=dict(w.details),
                    )
                )
        working = working.replace(block, "", 1)

    append_visible(segments, working, fmt="md", extra={"kind": "body"})

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="md", metadata=metadata)

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="md",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_markdown_path(path: Path) -> ExtractionResult:
    result = extract_markdown_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")