"""Source labels for MCP content scans (audit + dashboard)."""

from __future__ import annotations

ALLOWED_CONTENT_SOURCE_TYPES = frozenset(
    {
        "file",
        "web",
        "tool_output",
        "text",
        "email",
    }
)

_AUDIT_SOURCE_TYPES = frozenset(ALLOWED_CONTENT_SOURCE_TYPES | {"listing"})


def normalize_content_source_type(raw: str) -> str | None:
    cleaned = str(raw or "").strip().lower().replace(" ", "_")
    if cleaned in ALLOWED_CONTENT_SOURCE_TYPES:
        return cleaned
    return None


def normalize_audit_source_type(raw: str) -> str:
    cleaned = str(raw or "").strip().lower().replace(" ", "_")
    if cleaned in _AUDIT_SOURCE_TYPES:
        return cleaned
    return "text"