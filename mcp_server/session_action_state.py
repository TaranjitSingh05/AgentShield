"""Per MCP connection session taint tracking."""

from __future__ import annotations

from dataclasses import dataclass, field

from security_engine.action_guard import TaintEvent, exposure_should_taint

_MAX_TAINT_EVENTS = 12


@dataclass
class SessionActionState:
    session_id: str
    tainted: bool = False
    taint_events: list[TaintEvent] = field(default_factory=list)

    def record_exposure(
        self,
        *,
        decision: str,
        source_type: str,
        source_label: str,
        reason: str,
        content_delivered: bool,
    ) -> bool:
        """Record content exposure; return True if taint state changed to tainted."""

        should = exposure_should_taint(
            decision,
            source_type,
            content_delivered=content_delivered,
        )
        if not should:
            return False
        event = TaintEvent(
            source_type=str(source_type or "text").strip().lower()[:64],
            source_label=str(source_label or "-")[:256],
            decision=str(decision or "")[:32],
            reason=str(reason or "")[:300],
        )
        self.taint_events.append(event)
        if len(self.taint_events) > _MAX_TAINT_EVENTS:
            self.taint_events = self.taint_events[-_MAX_TAINT_EVENTS:]
        if not self.tainted:
            self.tainted = True
            return True
        return False

    def taint_summaries(self) -> list[str]:
        return [event.plain_summary() for event in self.taint_events]