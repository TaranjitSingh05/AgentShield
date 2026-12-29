"""Action guard policy and session taint rules (no web stack dependencies)."""

from security_engine.action_guard.policy import (
    ActionGuardPolicy,
    ActionKind,
    PolicyEffect,
    classify_action,
    default_policy,
    effect_for_action,
    load_policy_from_mapping,
    normalize_action_type,
)
from security_engine.action_guard.taint import (
    TaintEvent,
    exposure_should_taint,
    is_untrusted_source_type,
)

__all__ = [
    "ActionGuardPolicy",
    "ActionKind",
    "PolicyEffect",
    "TaintEvent",
    "classify_action",
    "default_policy",
    "effect_for_action",
    "exposure_should_taint",
    "is_untrusted_source_type",
    "load_policy_from_mapping",
    "normalize_action_type",
]