from __future__ import annotations

import re
from dataclasses import dataclass

from security_engine.rule_engine.config import ExclusionRule, PatternConfig, SequenceRule
from security_engine.rule_engine.normalize import NormalizedText


@dataclass(frozen=True)
class CompiledPattern:
    rule_id: str
    category: str
    severity: str
    explanation: str
    regex: re.Pattern[str]
    is_exclusion: bool


class RuleMatcher:
    def __init__(self, config: PatternConfig) -> None:
        self._config = config
        gap = config.max_words_between_parts
        self._rules = [_compile_rule(rule, gap) for rule in config.rules]
        self._exclusions = [
            _compile_exclusion(ex, gap) for ex in config.exclusions
        ]

    def find_matches(self, normed: NormalizedText) -> list[tuple[CompiledPattern, int, int]]:
        text = normed.normalized
        hits: list[tuple[CompiledPattern, int, int]] = []
        exclusion_spans = self._exclusion_spans(text)

        for compiled in self._rules:
            for match in compiled.regex.finditer(text):
                start, end = match.span()
                if _overlaps_exclusion(start, end, exclusion_spans):
                    continue
                hits.append((compiled, start, end))

        return hits

    def _exclusion_spans(self, text: str) -> list[tuple[int, int]]:
        spans: list[tuple[int, int]] = []
        for compiled in self._exclusions:
            for match in compiled.regex.finditer(text):
                spans.append(match.span())
        return spans


def _overlaps_exclusion(start: int, end: int, exclusion_spans: list[tuple[int, int]]) -> bool:
    for ex_start, ex_end in exclusion_spans:
        if start < ex_end and end > ex_start:
            return True
    return False


def _compile_rule(rule: SequenceRule, gap: int) -> CompiledPattern:
    if rule.regex:
        pattern = rule.regex
    else:
        pattern = _sequence_to_regex(rule.sequence, gap)
    return CompiledPattern(
        rule_id=rule.id,
        category=rule.category,
        severity=rule.severity,
        explanation=rule.explanation,
        regex=re.compile(pattern, re.IGNORECASE | re.DOTALL),
        is_exclusion=False,
    )


def _compile_exclusion(exclusion: ExclusionRule, gap: int) -> CompiledPattern:
    pattern = _sequence_to_regex(exclusion.sequence, gap)
    return CompiledPattern(
        rule_id=exclusion.id,
        category="exclusion",
        severity="low",
        explanation="benign exclusion",
        regex=re.compile(pattern, re.IGNORECASE | re.DOTALL),
        is_exclusion=True,
    )


def _sequence_to_regex(sequence: list[list[str]], gap: int) -> str:
    if not sequence:
        raise ValueError("sequence must not be empty")
    parts = [_part_to_regex(part) for part in sequence]
    # Allow punctuation and up to `gap` intervening words between required tokens.
    between = rf"\W+(?:\w+\W+){{0,{gap}}}"
    return r"\b" + between.join(parts) + r"\b"


def _part_to_regex(part: list[str]) -> str:
    alts: list[str] = []
    for alt in part:
        alt = alt.strip().lower()
        if " " in alt:
            alts.append(re.escape(alt).replace(r"\ ", r"\s+"))
        else:
            alts.append(re.escape(alt))
    return "(?:" + "|".join(alts) + ")"