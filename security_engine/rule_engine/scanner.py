from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from security_engine.rule_engine.config import PatternConfig, load_patterns
from security_engine.rule_engine.matcher import RuleMatcher
from security_engine.rule_engine.normalize import normalize_text
from security_engine.rule_engine.types import MatchLocation, RuleMatch, RuleScanResult, Severity


@lru_cache(maxsize=4)
def _matcher_for(path: str | None) -> RuleMatcher:
    config = load_patterns(Path(path) if path else None)
    return RuleMatcher(config)


def scan_text(text: str, *, patterns_path: Path | None = None) -> RuleScanResult:
    normed = normalize_text(text)
    matcher = _matcher_for(str(patterns_path) if patterns_path else None)
    raw_hits = matcher.find_matches(normed)

    matches: list[RuleMatch] = []
    seen: set[tuple[str, int, int]] = set()
    for compiled, start, end in raw_hits:
        key = (compiled.rule_id, start, end)
        if key in seen:
            continue
        seen.add(key)
        orig_start, orig_end = normed.span_to_original(start, end)
        matched_text = text[orig_start:orig_end]
        try:
            severity = Severity(compiled.severity)
        except ValueError:
            severity = Severity.MEDIUM
        matches.append(
            RuleMatch(
                rule_id=compiled.rule_id,
                category=compiled.category,
                matched_text=matched_text,
                location=MatchLocation(char_start=orig_start, char_end=orig_end),
                severity=severity,
                explanation=compiled.explanation,
            )
        )

    matches.sort(key=lambda m: (m.location.char_start, m.rule_id))
    return RuleScanResult(text=text, matches=matches)


def get_pattern_config(patterns_path: Path | None = None) -> PatternConfig:
    return load_patterns(patterns_path)


def clear_pattern_cache() -> None:
    _matcher_for.cache_clear()