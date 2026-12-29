"""Configurable effects for sensitive agent actions under session taint."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping

ACTION_TYPES = frozenset(
    {
        "send_email",
        "upload_or_post_data",
        "run_command",
        "delete_or_modify_files",
        "install_software",
        "make_payment",
        "share_credentials",
        "other",
    }
)


class ActionKind(str, Enum):
    HARMLESS = "harmless"
    OUTBOUND = "outbound"
    DESTRUCTIVE = "destructive"
    OTHER = "other"


class PolicyEffect(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


@dataclass(frozen=True)
class ActionGuardPolicy:
    """How to treat sensitive actions when the MCP session is tainted."""

    enabled: bool = True
    approval_timeout_sec: float = 300.0
    tainted_outbound: PolicyEffect = PolicyEffect.REQUIRE_APPROVAL
    tainted_destructive: PolicyEffect = PolicyEffect.DENY
    tainted_other: PolicyEffect = PolicyEffect.REQUIRE_APPROVAL

    def effect_for_kind(self, kind: ActionKind, *, tainted: bool) -> PolicyEffect:
        if not self.enabled:
            return PolicyEffect.ALLOW
        if not tainted:
            return PolicyEffect.ALLOW
        if kind == ActionKind.OUTBOUND:
            return self.tainted_outbound
        if kind == ActionKind.DESTRUCTIVE:
            return self.tainted_destructive
        if kind == ActionKind.OTHER:
            return self.tainted_other
        return PolicyEffect.ALLOW


def default_policy() -> ActionGuardPolicy:
    return ActionGuardPolicy()


def normalize_action_type(raw: str) -> str | None:
    cleaned = str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")
    if cleaned in ACTION_TYPES:
        return cleaned
    return None


_OUTBOUND = frozenset(
    {"send_email", "upload_or_post_data", "make_payment", "share_credentials"}
)
_DESTRUCTIVE = frozenset(
    {"run_command", "delete_or_modify_files", "install_software"}
)


def classify_action(action_type: str) -> ActionKind:
    normalized = normalize_action_type(action_type)
    if normalized is None:
        return ActionKind.OTHER
    if normalized in _OUTBOUND:
        return ActionKind.OUTBOUND
    if normalized in _DESTRUCTIVE:
        return ActionKind.DESTRUCTIVE
    if normalized == "other":
        return ActionKind.OTHER
    return ActionKind.OTHER


def effect_for_action(
    policy: ActionGuardPolicy,
    *,
    action_type: str,
    tainted: bool,
) -> PolicyEffect:
    kind = classify_action(action_type)
    return policy.effect_for_kind(kind, tainted=tainted)


def _parse_effect(raw: object, default: PolicyEffect) -> PolicyEffect:
    if raw is None:
        return default
    text = str(raw).strip().lower().replace(" ", "_")
    for candidate in PolicyEffect:
        if text == candidate.value:
            return candidate
    if text in {"approve", "approval", "ask"}:
        return PolicyEffect.REQUIRE_APPROVAL
    return default


def load_policy_from_mapping(data: Mapping[str, Any] | None) -> ActionGuardPolicy:
    if not data:
        return default_policy()
    base = default_policy()
    timeout = data.get("approvalTimeoutSec", data.get("approval_timeout_sec"))
    timeout_f = base.approval_timeout_sec
    if timeout is not None:
        try:
            timeout_f = max(5.0, float(timeout))
        except (TypeError, ValueError):
            pass
    return ActionGuardPolicy(
        enabled=bool(data.get("enabled", base.enabled)),
        approval_timeout_sec=timeout_f,
        tainted_outbound=_parse_effect(
            data.get("taintedOutbound", data.get("tainted_outbound")),
            base.tainted_outbound,
        ),
        tainted_destructive=_parse_effect(
            data.get("taintedDestructive", data.get("tainted_destructive")),
            base.tainted_destructive,
        ),
        tainted_other=_parse_effect(
            data.get("taintedOther", data.get("tainted_other")),
            base.tainted_other,
        ),
    )