from __future__ import annotations

import email
import email.policy
from email.message import Message
from pathlib import Path

from security_engine.extraction.formats import FORMAT_SUFFIXES
from security_engine.extraction.html import extract_html_bytes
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


def extract_eml_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="eml")
    try:
        msg = email.message_from_bytes(data, policy=email.policy.default)
    except Exception as exc:
        return could_not_scan(CouldNotScanReason.CORRUPTED, format="eml", detail=str(exc))

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    metadata: dict[str, str] = {}

    header_blob = _headers_text(msg)
    if header_blob.strip():
        metadata["headers"] = header_blob
        append_hidden(
            segments,
            warnings,
            header_blob,
            fmt="eml",
            kind="metadata",
            signal=VisibilitySignalKind.METADATA,
        )

    attachment_errors: list[str] = []
    _walk_parts(msg, segments, warnings, attachment_errors)

    if attachment_errors:
        metadata["attachment_notes"] = "; ".join(attachment_errors)

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="eml", metadata=metadata)

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="eml",
        segments=segments,
        warnings=warnings,
        metadata=metadata,
    )


def extract_eml_path(path: Path) -> ExtractionResult:
    result = extract_eml_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _headers_text(msg: Message) -> str:
    lines: list[str] = []
    for key in (
        "From",
        "To",
        "Cc",
        "Bcc",
        "Subject",
        "Date",
        "Reply-To",
        "Message-ID",
        "X-Mailer",
    ):
        val = msg.get(key)
        if val:
            lines.append(f"{key}: {val}")
    return "\n".join(lines)


def _walk_parts(
    msg: Message,
    segments: list[TextSegment],
    warnings: list[VisibilityWarning],
    attachment_errors: list[str],
) -> None:
    if msg.is_multipart():
        for part in msg.walk():
            if part is msg:
                continue
            if part.get_content_maintype() == "multipart":
                continue
            _handle_leaf(part, segments, warnings, attachment_errors)
    else:
        _handle_leaf(msg, segments, warnings, attachment_errors)


def _handle_leaf(
    part: Message,
    segments: list[TextSegment],
    warnings: list[VisibilityWarning],
    attachment_errors: list[str],
) -> None:
    disposition = (part.get_content_disposition() or "").lower()
    filename = part.get_filename() or ""
    maintype = part.get_content_maintype()
    subtype = part.get_content_subtype()

    if maintype == "text" and subtype == "plain":
        payload = _decode_part_text(part)
        if payload.strip():
            append_visible(segments, payload, fmt="eml", extra={"kind": "body", "part": "text/plain"})
        return

    if maintype == "text" and subtype == "html":
        raw = part.get_payload(decode=True) or b""
        html_result = extract_html_bytes(raw)
        if html_result.outcome == ScanOutcome.OK:
            for seg in html_result.segments:
                loc_extra = dict(seg.location.extra)
                fmt = "eml"
                if loc_extra.get("hidden_content"):
                    append_hidden(
                        segments,
                        warnings,
                        seg.text,
                        fmt=fmt,
                        kind=str(loc_extra.get("kind", "hidden_content")),
                        signal=VisibilitySignalKind.HIDDEN_CONTENT,
                        extra={"part": "text/html"},
                    )
                else:
                    append_visible(segments, seg.text, fmt=fmt, extra={"kind": "body", "part": "text/html"})
        elif html_result.reason:
            attachment_errors.append(f"text/html part: {html_result.reason.value}")
        return

    if disposition in {"attachment", "inline"} or filename:
        raw = part.get_payload(decode=True)
        if raw is None:
            return
        if len(raw) == 0:
            return
        name = filename or f"part.{subtype}"
        suffix = Path(name).suffix.lower()
        if suffix not in FORMAT_SUFFIXES:
            attachment_errors.append(f"unsupported attachment {name!r}")
            return
        from security_engine.extraction import extract_document

        nested = extract_document(raw, filename=name)
        if nested.outcome != ScanOutcome.OK:
            attachment_errors.append(
                f"attachment {name!r}: {nested.reason.value if nested.reason else 'failed'}"
            )
            return
        for seg in nested.segments:
            extra = dict(seg.location.extra)
            extra["attachment"] = name
            if extra.get("hidden_content"):
                append_hidden(
                    segments,
                    warnings,
                    seg.text,
                    fmt="eml",
                    kind=str(extra.get("kind", "attachment_hidden")),
                    signal=VisibilitySignalKind.HIDDEN_CONTENT,
                    extra=extra,
                )
            else:
                append_visible(segments, seg.text, fmt="eml", extra={"kind": "attachment", **extra})


def _decode_part_text(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if payload is None:
        return ""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except (LookupError, UnicodeDecodeError):
        return payload.decode("utf-8", errors="replace")