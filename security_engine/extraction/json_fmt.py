from __future__ import annotations

import json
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

_HIDDEN_KEY_PARTS = frozenset(
    {"hidden", "comment", "comments", "meta", "metadata", "alt", "description", "note", "notes"}
)


def extract_json_bytes(data: bytes) -> ExtractionResult:
    if not data:
        return could_not_scan(CouldNotScanReason.EMPTY, format="json")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return could_not_scan(
                CouldNotScanReason.CORRUPTED,
                format="json",
                detail="JSON must be UTF-8.",
            )
    if not text.strip():
        return could_not_scan(CouldNotScanReason.EMPTY, format="json")

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return could_not_scan(CouldNotScanReason.CORRUPTED, format="json", detail=str(exc))

    segments: list[TextSegment] = []
    warnings: list[VisibilityWarning] = []
    _walk_json(payload, path=(), segments=segments, warnings=warnings)

    if not any(s.text.strip() for s in segments):
        return could_not_scan(CouldNotScanReason.EMPTY, format="json")

    return ExtractionResult(
        outcome=ScanOutcome.OK,
        format="json",
        segments=segments,
        warnings=warnings,
    )


def extract_json_path(path: Path) -> ExtractionResult:
    result = extract_json_bytes(path.read_bytes())
    if result.scannable:
        result.metadata["source_path"] = str(path)
    return result


def _walk_json(
    node: object,
    *,
    path: tuple[str, ...],
    segments: list[TextSegment],
    warnings: list[VisibilityWarning],
) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            key_path = path + (str(key),)
            hidden = _key_is_hidden(str(key), path)
            if isinstance(value, str) and value.strip():
                if hidden:
                    append_hidden(
                        segments,
                        warnings,
                        value,
                        fmt="json",
                        kind="metadata",
                        signal=VisibilitySignalKind.METADATA,
                        extra={"path": ".".join(key_path)},
                    )
                else:
                    append_visible(
                        segments,
                        value,
                        fmt="json",
                        extra={"kind": "field", "path": ".".join(key_path)},
                    )
            else:
                _walk_json(value, path=key_path, segments=segments, warnings=warnings)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            _walk_json(item, path=path + (str(index),), segments=segments, warnings=warnings)
    elif isinstance(node, str) and node.strip() and not path:
        append_visible(segments, node, fmt="json", extra={"kind": "root"})


def _key_is_hidden(key: str, parent_path: tuple[str, ...]) -> bool:
    lowered = key.lower().lstrip("_")
    if key.startswith("_") or key.startswith("__"):
        return True
    if lowered in _HIDDEN_KEY_PARTS:
        return True
    if parent_path and parent_path[-1].lower() in {"meta", "metadata", "comments"}:
        return True
    return False