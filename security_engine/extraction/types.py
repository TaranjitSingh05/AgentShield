from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


class ScanOutcome(str, Enum):
    """Extraction finished successfully; content may proceed to detectors."""

    OK = "ok"
    COULD_NOT_SCAN = "could_not_scan"


class CouldNotScanReason(str, Enum):
    EMPTY = "empty"
    ENCRYPTED = "encrypted"
    CORRUPTED = "corrupted"
    IMAGE_ONLY = "image_only"
    OVERSIZED = "oversized"
    UNSUPPORTED_FORMAT = "unsupported_format"


class VisibilitySignalKind(str, Enum):
    """Heuristic signals only — not evidence of an attack."""

    INVISIBLE_TEXT = "invisible_text"
    EXTREMELY_SMALL_TEXT = "extremely_small_text"
    HIDDEN_DOCX_RUN = "hidden_docx_run"
    HIDDEN_CONTENT = "hidden_content"
    METADATA = "metadata"
    ANNOTATION = "annotation"
    COMMENT = "comment"
    ALT_TEXT = "alt_text"


@dataclass(frozen=True)
class DocumentLocation:
    """Where a span of text came from within the source file."""

    format: Literal["pdf", "docx", "txt", "html"]
    page_number: int | None = None
    docx_part: str | None = None
    docx_part_index: int | None = None
    annotation_index: int | None = None
    line_start: int | None = None
    line_end: int | None = None
    byte_start: int | None = None
    byte_end: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"format": self.format}
        if self.page_number is not None:
            out["page_number"] = self.page_number
        if self.docx_part is not None:
            out["docx_part"] = self.docx_part
        if self.docx_part_index is not None:
            out["docx_part_index"] = self.docx_part_index
        if self.annotation_index is not None:
            out["annotation_index"] = self.annotation_index
        if self.line_start is not None:
            out["line_start"] = self.line_start
        if self.line_end is not None:
            out["line_end"] = self.line_end
        if self.byte_start is not None:
            out["byte_start"] = self.byte_start
        if self.byte_end is not None:
            out["byte_end"] = self.byte_end
        if self.extra:
            out["extra"] = dict(self.extra)
        return out


@dataclass(frozen=True)
class TextSegment:
    text: str
    location: DocumentLocation


@dataclass(frozen=True)
class VisibilityWarning:
    """Library-detected anomaly; treat as a warning signal, not proof of malice."""

    kind: VisibilitySignalKind
    message: str
    location: DocumentLocation
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "message": self.message,
            "location": self.location.to_dict(),
            "details": dict(self.details),
        }


@dataclass(frozen=True)
class TextChunk:
    """Overlapping window over concatenated extract text for downstream scanning."""

    index: int
    text: str
    global_char_start: int
    global_char_end: int
    locations: tuple[DocumentLocation, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "text": self.text,
            "global_char_start": self.global_char_start,
            "global_char_end": self.global_char_end,
            "locations": [loc.to_dict() for loc in self.locations],
        }


@dataclass
class ExtractionResult:
    outcome: ScanOutcome
    reason: CouldNotScanReason | None = None
    detail: str | None = None
    segments: list[TextSegment] = field(default_factory=list)
    chunks: list[TextChunk] = field(default_factory=list)
    warnings: list[VisibilityWarning] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    format: str | None = None

    @property
    def scannable(self) -> bool:
        return self.outcome == ScanOutcome.OK

    def to_dict(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome.value,
            "reason": self.reason.value if self.reason else None,
            "detail": self.detail,
            "format": self.format,
            "metadata": dict(self.metadata),
            "warnings": [w.to_dict() for w in self.warnings],
            "segments": [
                {"text": s.text, "location": s.location.to_dict()} for s in self.segments
            ],
            "chunks": [c.to_dict() for c in self.chunks],
        }


def could_not_scan(
    reason: CouldNotScanReason,
    *,
    detail: str | None = None,
    format: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExtractionResult:
    return ExtractionResult(
        outcome=ScanOutcome.COULD_NOT_SCAN,
        reason=reason,
        detail=detail,
        format=format,
        metadata=dict(metadata or {}),
    )