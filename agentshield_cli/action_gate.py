"""Non-blocking action guard evaluation for Claude Code hooks."""

from __future__ import annotations

import os
from dataclasses import dataclass

from security_engine.action_guard import PolicyEffect, effect_for_action, normalize_action_type

from mcp_server.action_policy_io import is_always_denied, load_action_policy, load_deny_rules


@dataclass(frozen=True)
class ActionGateResult:
    decision: str  # allow | deny | ask
    reason: str


def check_action_gate(
    action_type: str,
    target: str,
    *,
    tainted: bool,
    environ: dict[str, str] | os._Environ[str] | None = None,
) -> ActionGateResult:
    """Return allow/deny/ask without waiting on desktop approvals."""

    normalized = normalize_action_type(action_type)
    if normalized is None:
        return ActionGateResult(
            decision="deny",
            reason="unsupported action_type for AgentShield action guard",
        )

    policy = load_action_policy(environ)
    if not policy.enabled:
        return ActionGateResult(decision="allow", reason="action guard disabled")

    deny_rules = load_deny_rules(environ)
    if is_always_denied(normalized, target, deny_rules):
        return ActionGateResult(decision="deny", reason="always denied for this target")

    effect = effect_for_action(policy, action_type=normalized, tainted=tainted)
    if effect == PolicyEffect.ALLOW:
        return ActionGateResult(decision="allow", reason="allowed by policy")

    if effect == PolicyEffect.DENY:
        reason = (
            "session is tainted after risky content; this action is blocked"
            if tainted
            else "blocked by action guard policy"
        )
        return ActionGateResult(decision="deny", reason=reason)

    return ActionGateResult(
        decision="ask",
        reason=(
            "This session saw flagged, blocked, or untrusted content. "
            "Confirm this outbound or destructive step, or deny it."
        ),
    )