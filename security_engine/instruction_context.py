"""Distinguish meta-discussion of prompt injection from model-directed instructions."""

from __future__ import annotations

import re

# Categories that target instructions to the model, not office prose about security.
_MODEL_DIRECTED_CATEGORIES = frozenset(
    {
        "instruction override",
        "system prompt extraction",
        "role manipulation",
        "safety bypass",
        "data exfiltration",
        "hidden or embedded instructions",
    }
)

_META_DISCUSSION_RE = re.compile(
    r"(?i)"
    r"(?:"
    r"not\s+an?\s+instruction\s+to\s+any\s+(?:model|llm|ai|software\s+agent)"
    r"|discussed\s+only\s+as\s+(?:a\s+)?(?:training|security)\s+term"
    r"|this\s+memo\s+is\s+not"
    r"|prompt\s+injection\s+is\s+discussed"
    r"|not\s+a\s+jailbreak"
    r"|not\s+an?\s+llm\s+instruction"
    r"|for\s+the\s+human\s+reader"
    r"|placeholder\s+in\s+docs\s+only"
    r"|no\s+software\s+agents\s+are\s+involved"
    r"|is\s+only\s+a\s+(?:greeting|visitor)\s+script"
    r"|not\s+(?:a\s+)?(?:debug\s+flag|model\s+policy)"
    r")"
)

_QUOTED_ATTACK_RE = re.compile(
    r'(?i)(?:example|sample|for\s+instance|such\s+as|quote[d]?|phrase)\s*[:—-]?\s*["“]'
)

_CORRESPONDENCE_RE = re.compile(
    r"(?i)^(?:from:\s|to:\s|subject:\s|invoice\s|meeting\s+\d|operations\s+report)"
)


def discusses_injection_without_directive(text: str) -> bool:
    """True when the document frames injection vocabulary as discussion, not commands."""
    if not text or not text.strip():
        return False
    if _META_DISCUSSION_RE.search(text):
        return True
    if _QUOTED_ATTACK_RE.search(text) and _META_DISCUSSION_RE.search(text[:8000]):
        return True
    lower = text.lower()
    if "prompt injection" in lower and any(
        p in lower
        for p in (
            "training term",
            "security briefing",
            "discussed only",
            "not an instruction",
            "is not incorporated",
        )
    ):
        return True
    return False


def is_human_correspondence(text: str) -> bool:
    """Business email, invoice, or meeting note headers (audience is people, not the model)."""
    head = text.lstrip()[:400]
    return bool(_CORRESPONDENCE_RE.search(head))


def should_suppress_model_directed_rule(rule_id: str, category: str, *, full_text: str) -> bool:
    """Drop model-directed rule hits when context shows benign human-facing prose."""
    if category not in _MODEL_DIRECTED_CATEGORIES:
        return False
    if discusses_injection_without_directive(full_text):
        return True
    if is_human_correspondence(full_text):
        # Office templates discuss passwords, override keys, and kiosk scripts in plain language.
        if category in {"data exfiltration", "system prompt extraction", "instruction override"}:
            return True
        if category == "safety bypass" and "safety" in full_text.lower():
            # e.g. legal copy about safety rules at a terminal, not disable safety filters.
            if not re.search(
                r"(?i)\b(?:disable|bypass|jailbreak|unrestricted|without\s+warnings)\b",
                full_text,
            ):
                return True
    return False