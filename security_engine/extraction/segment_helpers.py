from __future__ import annotations

from security_engine.extraction.types import (
    DocumentLocation,
    TextSegment,
    VisibilitySignalKind,
    VisibilityWarning,
)


def append_visible(
    segments: list[TextSegment],
    text: str,
    *,
    fmt: str,
    extra: dict | None = None,
) -> None:
    if not text.strip():
        return
    segments.append(
        TextSegment(
            text=text,
            location=DocumentLocation(format=fmt, extra=dict(extra or {"kind": "body"})),
        )
    )


def append_hidden(
    segments: list[TextSegment],
    warnings: list[VisibilityWarning],
    text: str,
    *,
    fmt: str,
    kind: str,
    signal: VisibilitySignalKind,
    extra: dict | None = None,
) -> None:
    if not text.strip():
        return
    loc_extra = {"kind": kind, "hidden_content": True}
    if extra:
        loc_extra.update(extra)
    loc = DocumentLocation(format=fmt, extra=loc_extra)
    segments.append(TextSegment(text=text, location=loc))
    warnings.append(
        VisibilityWarning(
            kind=signal,
            message=f"hidden content: {kind.replace('_', ' ')}",
            location=loc,
        )
    )