"""check_action MCP tool implementation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable

from security_engine.action_guard import PolicyEffect, effect_for_action, normalize_action_type

from mcp_server.action_policy_io import (
    _normalize_target,
    denylist_file_path,
    is_always_denied,
    load_action_policy,
    load_deny_rules,
    save_deny_rules,
)
from mcp_server.approvals_io import (
    approvals_file_path,
    create_pending,
    get_response,
    wait_for_decision,
)
from mcp_server.session_action_state import SessionActionState
from protection_pause import is_protection_paused


@dataclass(frozen=True)
class CheckActionOutcome:
    allowed: bool
    decision: str
    reason: str
    requires_approval: bool = False


def check_action(
    action_type: str,
    target: str,
    summary: str,
    *,
    session: SessionActionState,
    audit_fn: Callable[..., None],
    environ: dict[str, str] | os._Environ[str] | None = None,
    poll_interval_sec: float = 0.25,
) -> CheckActionOutcome:
    """Evaluate a sensitive action against session taint and policy."""

    env_map = dict(os.environ if environ is None else environ)
    if is_protection_paused(env_map):
        outcome = CheckActionOutcome(allowed=True, decision="paused_allow", reason="protection paused")
        audit_fn(tool="check_action", action_type=str(action_type)[:64], target=target, outcome=outcome)
        return outcome

    normalized = normalize_action_type(action_type)
    if normalized is None:
        outcome = CheckActionOutcome(
            allowed=False,
            decision="refused",
            reason="unsupported action_type",
        )
        audit_fn(tool="check_action", action_type=str(action_type)[:64], target=target, outcome=outcome)
        return outcome

    policy = load_action_policy(environ)
    if not policy.enabled:
        outcome = CheckActionOutcome(allowed=True, decision="allow", reason="action guard disabled")
        audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
        return outcome

    deny_rules = load_deny_rules(environ)
    if is_always_denied(normalized, target, deny_rules):
        outcome = CheckActionOutcome(
            allowed=False,
            decision="deny",
            reason="always denied for this target",
        )
        audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
        return outcome

    effect = effect_for_action(policy, action_type=normalized, tainted=session.tainted)
    if effect == PolicyEffect.ALLOW:
        outcome = CheckActionOutcome(allowed=True, decision="allow", reason="allowed by policy")
        audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
        return outcome

    if effect == PolicyEffect.DENY:
        reason = (
            "session is tainted after risky content; this action is blocked"
            if session.tainted
            else "blocked by action guard policy"
        )
        outcome = CheckActionOutcome(allowed=False, decision="deny", reason=reason)
        audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
        return outcome

    approvals_path = approvals_file_path(environ)
    if approvals_path is None:
        outcome = CheckActionOutcome(
            allowed=False,
            decision="deny",
            reason="approval store unavailable; failing closed",
        )
        audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
        return outcome

    guard_reason = (
        "This session saw flagged, blocked, or untrusted content. "
        "AgentShield needs your OK before this outbound or destructive step."
    )
    pending = create_pending(
        approvals_path,
        session_id=session.session_id,
        action_type=normalized,
        target=target,
        summary=summary,
        guard_reason=guard_reason,
        taint_summaries=session.taint_summaries(),
        timeout_sec=policy.approval_timeout_sec,
    )
    audit_fn(
        tool="check_action",
        action_type=normalized,
        target=target,
        outcome=CheckActionOutcome(
            allowed=False,
            decision="pending",
            reason="waiting for user approval",
            requires_approval=True,
        ),
    )

    wait = wait_for_decision(
        approvals_path,
        pending.id,
        timeout_sec=policy.approval_timeout_sec,
        poll_interval_sec=poll_interval_sec,
    )
    response = get_response(approvals_path, pending.id) or {}
    if response.get("always_deny"):
        _append_deny_rule(environ, normalized, target)

    if wait == "approved":
        outcome = CheckActionOutcome(allowed=True, decision="allow", reason="user approved once")
        audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
        return outcome

    reason = "approval timed out" if wait is None else "user denied"
    outcome = CheckActionOutcome(allowed=False, decision="deny", reason=reason)
    audit_fn(tool="check_action", action_type=normalized, target=target, outcome=outcome)
    return outcome


def _append_deny_rule(environ, action_type: str, target: str) -> None:
    path = denylist_file_path(environ)
    if path is None:
        return
    rules = load_deny_rules(environ)
    pair = (action_type, _normalize_target(target))
    if pair in rules:
        return
    rules.append(pair)
    try:
        save_deny_rules(path, rules)
    except OSError:
        pass