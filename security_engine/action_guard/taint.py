"""When an MCP assistant session should be marked tainted."""

from __future__ import annotations

from dataclasses import dataclass

_UNTRUSTED_SOURCE_TYPES = frozenset({"web", "email", "tool_output"})
_RISKY_DECISIONS = frozenset({"block", "flag", "failed"})


@dataclass(frozen=True)
class TaintEvent:
    source_type: str
    source_label: str
    decision: str
    reason: str

    def plain_summary(self) -> str:
        label = self.source_label if self.source_label and self.source_label != "-" else self.source_type
        return f"{label} ({self.decision})"


def is_untrusted_source_type(source_type: str) -> bool:
    return str(source_type or "").strip().lower() in _UNTRUSTED_SOURCE_TYPES


def exposure_should_taint(
    decision: str,
    source_type: str,
    *,
    content_delivered: bool,
) -> bool:
    """Return True when exposure to this content should taint the session."""

    normalized_decision = str(decision or "").strip().lower()
    normalized_type = str(source_type or "").strip().lower()

    if normalized_decision in _RISKY_DECISIONS:
        return True
    if normalized_decision == "refused":
        return True
    if is_untrusted_source_type(normalized_type) and content_delivered:
        return True
    if is_untrusted_source_type(normalized_type) and normalized_decision in {"allow", "ok"}:
        return True
    return False