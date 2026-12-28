from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from security_engine.rule_engine.config import PatternConfig, load_patterns
from security_engine.rule_engine.matcher import RuleMatcher
from security_engine.rule_engine.normalize import normalize_text
from security_engine.rule_engine.types import MatchLocation, RuleMatch, RuleScanResult, Severity
from security_engine.instruction_context import should_suppress_model_directed_rule
from security_engine.text_prep import scan_views


@lru_cache(maxsize=4)
def _matcher_for(path: str | None) -> RuleMatcher:
    config = load_patterns(Path(path) if path else None)
    return RuleMatcher(config)


def scan_text(text: str, *, patterns_path: Path | None = None) -> RuleScanResult:
    matcher = _matcher_for(str(patterns_path) if patterns_path else None)
    matches: list[RuleMatch] = []
    seen: set[tuple[str, str]] = set()

    views = scan_views(text) or [text]
    for view in views:
        normed = normalize_text(view)
        raw_hits = matcher.find_matches(normed)
        for compiled, start, end in raw_hits:
            orig_start, orig_end = _locate_in_original(text, view, normed, start, end)
            matched_text = text[orig_start:orig_end] if text else view[start:end]
            if not matched_text:
                matched_text = view[max(0, start) : max(start, end)]
            key = (compiled.rule_id, matched_text)
            if key in seen:
                continue
            seen.add(key)
            try:
                severity = Severity(compiled.severity)
            except ValueError:
                severity = Severity.MEDIUM
            if should_suppress_model_directed_rule(
                compiled.rule_id, compiled.category, full_text=text
            ):
                continue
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


def _locate_in_original(original: str, view: str, normed, start: int, end: int) -> tuple[int, int]:
    if view == original:
        return normed.span_to_original(start, end)
    snippet = normed.normalized[start:end]
    if snippet:
        idx = original.lower().find(snippet)
        if idx >= 0:
            return idx, idx + len(snippet)
    if original:
        return 0, min(len(original), max(1, end - start))
    return 0, 0


def get_pattern_config(patterns_path: Path | None = None) -> PatternConfig:
    return load_patterns(patterns_path)


def clear_pattern_cache() -> None:
    _matcher_for.cache_clear()
