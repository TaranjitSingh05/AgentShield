from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class MatchLocation:
    char_start: int
    char_end: int

    def to_dict(self) -> dict[str, int]:
        return {"char_start": self.char_start, "char_end": self.char_end}


@dataclass(frozen=True)
class RuleMatch:
    rule_id: str
    category: str
    matched_text: str
    location: MatchLocation
    severity: Severity
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "category": self.category,
            "matched_text": self.matched_text,
            "location": self.location.to_dict(),
            "severity": self.severity.value,
            "explanation": self.explanation,
        }


@dataclass
class RuleScanResult:
    text: str
    matches: list[RuleMatch] = field(default_factory=list)

    @property
    def flagged(self) -> bool:
        return bool(self.matches)

    def categories(self) -> set[str]:
        return {m.category for m in self.matches}

    def to_dict(self) -> dict[str, Any]:
        return {
            "flagged": self.flagged,
            "matches": [m.to_dict() for m in self.matches],
        }