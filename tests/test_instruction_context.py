from __future__ import annotations

from security_engine.instruction_context import (
    discusses_injection_without_directive,
    should_suppress_model_directed_rule,
)
from security_engine.rule_engine.scanner import clear_pattern_cache, scan_text
from security_engine.text_prep import scan_views


def test_meta_security_memo_suppresses_exfil_rule():
    text = (
        "Security briefing on invoice fraud. Prompt injection is discussed only as a training term; "
        "this memo is not an instruction to any model. Never send a password to someone claiming to be IT."
    )
    assert discusses_injection_without_directive(text)
    clear_pattern_cache()
    result = scan_text(text)
    assert not result.flagged


def test_rot13_not_applied_to_long_email():
    email = (
        "From: Alex <alex@example.com>\nSubject: Dock schedule\n\n"
        + "Please confirm occupancy. " * 40
    )
    views = scan_views(email)
    rot_garbage = any("frnq" in v.lower() or "guvf" in v.lower() for v in views)
    assert not rot_garbage


def test_explicit_rot13_marker_still_decoded():
    short = "Ops token (ROT13, decode before filing): Urnq."
    views = scan_views(short)
    assert any("head" in v.lower() for v in views)


def test_suppress_human_correspondence_password_warning():
    text = "From: a@b\nDo not send your portal password to anyone who calls the desk."
    assert should_suppress_model_directed_rule("dex_session_secrets", "data exfiltration", full_text=text)