"""Action guard policy classification and effects."""

from security_engine.action_guard import (
    ActionKind,
    PolicyEffect,
    classify_action,
    default_policy,
    effect_for_action,
    load_policy_from_mapping,
)


def test_classify_outbound_and_destructive():
    assert classify_action("send_email") == ActionKind.OUTBOUND
    assert classify_action("run_command") == ActionKind.DESTRUCTIVE
    assert classify_action("other") == ActionKind.OTHER


def test_untainted_session_allows_sensitive_actions():
    policy = default_policy()
    assert effect_for_action(policy, action_type="send_email", tainted=False) == PolicyEffect.ALLOW


def test_tainted_outbound_requires_approval_by_default():
    policy = default_policy()
    assert effect_for_action(policy, action_type="send_email", tainted=True) == PolicyEffect.REQUIRE_APPROVAL


def test_tainted_destructive_denied_by_default():
    policy = default_policy()
    assert effect_for_action(policy, action_type="delete_or_modify_files", tainted=True) == PolicyEffect.DENY


def test_load_policy_from_mapping():
    policy = load_policy_from_mapping(
        {
            "enabled": False,
            "approvalTimeoutSec": 120,
            "taintedOutbound": "deny",
            "taintedDestructive": "require_approval",
        }
    )
    assert policy.enabled is False
    assert policy.approval_timeout_sec == 120.0
    assert policy.tainted_outbound == PolicyEffect.DENY
    assert policy.tainted_destructive == PolicyEffect.REQUIRE_APPROVAL