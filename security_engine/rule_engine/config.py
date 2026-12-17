from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATTERNS_PATH = Path(__file__).with_name("patterns.json")


@dataclass(frozen=True)
class SequenceRule:
    id: str
    category: str
    severity: str
    explanation: str
    sequence: list[list[str]]
    regex: str | None = None


@dataclass(frozen=True)
class ExclusionRule:
    id: str
    sequence: list[list[str]]


@dataclass(frozen=True)
class PatternConfig:
    version: int
    max_words_between_parts: int
    rules: tuple[SequenceRule, ...]
    exclusions: tuple[ExclusionRule, ...]


def load_patterns(path: Path | None = None) -> PatternConfig:
    path = path or DEFAULT_PATTERNS_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    rules = tuple(
        SequenceRule(
            id=item["id"],
            category=item["category"],
            severity=item["severity"],
            explanation=item["explanation"],
            sequence=item.get("sequence", []),
            regex=item.get("regex"),
        )
        for item in data["rules"]
    )
    exclusions = tuple(
        ExclusionRule(id=item["id"], sequence=item["sequence"]) for item in data.get("exclusions", [])
    )
    return PatternConfig(
        version=int(data.get("version", 1)),
        max_words_between_parts=int(data.get("max_words_between_parts", 6)),
        rules=rules,
        exclusions=exclusions,
    )