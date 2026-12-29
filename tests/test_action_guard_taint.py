"""Session taint rules."""

from security_engine.action_guard import exposure_should_taint
from mcp_server.session_action_state import SessionActionState


def test_block_and_flag_always_taint():
    assert exposure_should_taint("block", "file", content_delivered=False) is True
    assert exposure_should_taint("flag", "text", content_delivered=False) is True


def test_untrusted_allow_taints_even_without_delivery():
    assert exposure_should_taint("allow", "web", content_delivered=False) is True
    assert exposure_should_taint("allow", "email", content_delivered=True) is True


def test_trusted_file_allow_without_taint():
    assert exposure_should_taint("allow", "file", content_delivered=True) is False


def test_session_state_records_taint_events():
    session = SessionActionState(session_id="abc")
    changed = session.record_exposure(
        decision="block",
        source_type="web",
        source_label="https://example/",
        reason="rules",
        content_delivered=False,
    )
    assert changed is True
    assert session.tainted is True
    assert session.taint_summaries()