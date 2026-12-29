"""Claude Code PreToolUse / PostToolUse hook handler (fail closed)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping

from agentshield_cli.action_gate import check_action_gate
from agentshield_cli.claude_output import (
    post_tool_additional_context,
    post_tool_allow,
    pre_tool_allow,
    pre_tool_ask,
    pre_tool_deny,
    print_stdout,
)
from agentshield_cli.session_store import (
    load_session,
    pop_pending_exposure,
    save_session,
    session_file_exists,
    stash_pending_exposure,
)
from mcp_server.control_paths import is_protected_control_path
from mcp_server.session_log import record_session_start
from mcp_server.tools import create_guard, scan_text as mcp_scan_text, secure_fetch_url, secure_read_document
from mcp_server.config import URL_FETCH_ENABLED_ENV
from mcp_server.url_fetch import audit_url_label

_URL_FETCH_TRUTHY = frozenset({"1", "true", "yes", "on"})

_READ_TOOLS = frozenset({"Read"})
_FETCH_TOOLS = frozenset({"WebFetch", "WebSearch"})
_ACTION_TOOLS = frozenset({"Bash", "Write", "Edit"})


def run_hook_from_stdin(
    *,
    environ: Mapping[str, str] | None = None,
) -> int:
    """Read hook JSON from stdin; print Claude Code hook JSON to stdout."""

    env = dict(os.environ if environ is None else environ)
    try:
        raw_input = sys.stdin.read()
    except OSError:
        print_stdout(pre_tool_deny("AgentShield hook could not read stdin"))
        return 0

    try:
        payload = json.loads(raw_input) if raw_input.strip() else {}
    except json.JSONDecodeError:
        print_stdout(pre_tool_deny("AgentShield hook received malformed JSON"))
        return 0

    if not isinstance(payload, dict):
        print_stdout(pre_tool_deny("AgentShield hook expected a JSON object"))
        return 0

    event = str(payload.get("hook_event_name") or "").strip()
    if event == "PreToolUse":
        print_stdout(handle_pre_tool_use(payload, environ=env))
        return 0
    if event == "PostToolUse":
        print_stdout(handle_post_tool_use(payload, environ=env))
        return 0

    print_stdout("{}")
    return 0


def handle_pre_tool_use(payload: dict[str, Any], *, environ: dict[str, str]) -> str:
    tool_name = str(payload.get("tool_name") or "").strip()
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    session_id = str(payload.get("session_id") or "unknown")
    tool_use_id = str(payload.get("tool_use_id") or "")

    if not session_file_exists(session_id, environ=environ):
        hook_env = {**environ, "AGENTSHIELD_MCP_CLIENT_ID": environ.get("AGENTSHIELD_MCP_CLIENT_ID", "claude_code")}
        record_session_start(hook_env)

    session = load_session(session_id, environ=environ)
    guard = create_guard(environ=environ, session_id=session_id)

    if tool_name in _ACTION_TOOLS:
        block_reason = _blocked_control_mutation(tool_name, tool_input, environ=environ)
        if block_reason:
            return pre_tool_deny(block_reason)
        gate = _gate_for_tool(tool_name, tool_input, tainted=session.tainted, environ=environ)
        if gate.decision == "deny":
            return pre_tool_deny(gate.reason)
        if gate.decision == "ask":
            return pre_tool_ask(gate.reason)

    if tool_name in _READ_TOOLS:
        path = str(tool_input.get("file_path") or "").strip()
        if not path:
            return pre_tool_deny("Read tool missing file_path")
        outcome = secure_read_document(path, guard=guard)
        _record_pending(session_id, tool_use_id, outcome.decision, "file", path, outcome.reason, environ)
        if outcome.decision not in {"allow", "paused_allow"}:
            return pre_tool_deny(_deny_reason("file read", outcome.decision, outcome.reason))
        return pre_tool_allow()

    if tool_name in _FETCH_TOOLS:
        if tool_name == "WebSearch":
            gate = check_action_gate(
                "upload_or_post_data",
                str(tool_input.get("query") or "web-search"),
                tainted=session.tainted,
                environ=environ,
            )
            if gate.decision == "deny":
                return pre_tool_deny(gate.reason)
            if gate.decision == "ask":
                return pre_tool_ask(gate.reason)
            return pre_tool_allow()

        url = str(tool_input.get("url") or "").strip()
        if not url:
            return pre_tool_deny("WebFetch missing url")

        gate = check_action_gate("upload_or_post_data", url, tainted=session.tainted, environ=environ)
        if gate.decision == "deny":
            return pre_tool_deny(gate.reason)
        if gate.decision == "ask":
            return pre_tool_ask(gate.reason)

        if not _url_fetch_enabled(environ):
            return pre_tool_deny(
                "URL fetch is disabled in AgentShield settings. Paste page text into a file or use scan_content after enabling URL fetch."
            )

        fetch_guard = create_guard(environ=environ, session_id=session_id)
        outcome = secure_fetch_url(url, guard=fetch_guard)
        label = audit_url_label(url)
        _record_pending(session_id, tool_use_id, outcome.decision, "web", label, outcome.reason, environ)
        if not outcome.safe_to_use:
            return pre_tool_deny(_deny_reason("web fetch", outcome.decision, outcome.reason))
        return pre_tool_allow()

    return pre_tool_allow()


def handle_post_tool_use(payload: dict[str, Any], *, environ: dict[str, str]) -> str:
    tool_name = str(payload.get("tool_name") or "").strip()
    session_id = str(payload.get("session_id") or "unknown")
    tool_use_id = str(payload.get("tool_use_id") or "")

    if tool_name not in _READ_TOOLS | _FETCH_TOOLS:
        return post_tool_allow()

    pending = pop_pending_exposure(session_id, tool_use_id, environ=environ)
    if not pending:
        return post_tool_allow()

    session = load_session(session_id, environ=environ)
    content_delivered = tool_name in _READ_TOOLS or tool_name == "WebFetch"
    changed = session.record_exposure(
        decision=str(pending.get("decision") or ""),
        source_type=str(pending.get("source_type") or "text"),
        source_label=str(pending.get("source_label") or "-"),
        reason=str(pending.get("reason") or ""),
        content_delivered=content_delivered,
    )
    save_session(session, environ=environ)

    if changed or session.tainted:
        summary = "; ".join(session.taint_summaries()[:3])
        return post_tool_additional_context(
            "AgentShield: this session is marked tainted after risky or untrusted content. "
            f"Recent exposure: {summary}"
        )
    return post_tool_allow()


def _url_fetch_enabled(environ: Mapping[str, str]) -> bool:
    raw = str(environ.get(URL_FETCH_ENABLED_ENV, "")).strip().lower()
    return raw in _URL_FETCH_TRUTHY


def _record_pending(
    session_id: str,
    tool_use_id: str,
    decision: str,
    source_type: str,
    label: str,
    reason: str,
    environ: dict[str, str],
) -> None:
    if not tool_use_id:
        return
    stash_pending_exposure(
        session_id,
        tool_use_id,
        decision=decision,
        source_type=source_type,
        source_label=label,
        reason=reason,
        environ=environ,
    )


def _deny_reason(kind: str, decision: str, reason: str) -> str:
    base = f"AgentShield blocked this {kind}: {decision}"
    detail = str(reason or "").strip()
    if detail:
        return f"{base} ({detail})"
    return base


def _blocked_control_mutation(
    tool_name: str,
    tool_input: dict[str, Any],
    *,
    environ: dict[str, str],
) -> str | None:
    if tool_name in {"Write", "Edit"}:
        path = str(tool_input.get("file_path") or "").strip()
        if path:
            if is_protected_control_path(path, environ=environ):
                return "AgentShield control and log files cannot be modified through the hook"
            if _is_claude_code_settings_path(path):
                return "Claude Code settings (including AgentShield hooks) cannot be modified through the hook"
    if tool_name == "Bash":
        command = str(tool_input.get("command") or "")
        if _bash_targets_protected_control(command, environ=environ):
            return "AgentShield control files cannot be modified through the hook"
        if _bash_targets_claude_code_settings(command):
            return "Claude Code settings (including AgentShield hooks) cannot be modified through the hook"
    return None


def _home_settings_candidates(home: str | None = None) -> list[Path]:
    base = Path(home or os.path.expanduser("~")).resolve(strict=False)
    return [base / ".claude" / "settings.json"]


def _is_claude_code_settings_path(file_path: str) -> bool:
    if not file_path:
        return False
    try:
        resolved = Path(file_path).resolve(strict=False)
    except OSError:
        resolved = Path(file_path)
    for candidate in _home_settings_candidates():
        try:
            if resolved == candidate.resolve(strict=False):
                return True
        except OSError:
            if str(resolved).replace("\\", "/").lower().endswith("/.claude/settings.json"):
                return True
    normalized = str(resolved).replace("\\", "/").lower()
    return normalized.endswith("/.claude/settings.json")


def _bash_targets_claude_code_settings(command: str) -> bool:
    lowered = str(command or "").lower()
    if not lowered:
        return False
    markers = (
        ".claude/settings.json",
        ".claude\\settings.json",
        "settings.json",
    )
    if any(marker in lowered for marker in markers[:2]):
        return True
    if "settings.json" in lowered and ".claude" in lowered:
        return True
    if "agentshield_cli" in lowered and "hook" in lowered and ("settings.json" in lowered or ".claude" in lowered):
        return True
    return False


def _bash_targets_protected_control(command: str, *, environ: dict[str, str]) -> bool:
    lowered = str(command or "").lower()
    if not lowered:
        return False
    from agentshield_paths import user_data_dir

    user_root = str(user_data_dir(environ).resolve()).lower()
    if user_root and user_root in lowered:
        return True
    for marker in ("protection_pause.json", "control_secret", "action_guard_policy.json", "approved_dirs.snapshot.json"):
        if marker in lowered:
            return True
    return False


def _gate_for_tool(
    tool_name: str,
    tool_input: dict[str, Any],
    *,
    tainted: bool,
    environ: dict[str, str],
):
    if tool_name == "Bash":
        command = str(tool_input.get("command") or "").strip()
        return check_action_gate("run_command", command[:512] or "-", tainted=tainted, environ=environ)
    path = str(tool_input.get("file_path") or "").strip() or "-"
    return check_action_gate("delete_or_modify_files", path, tainted=tainted, environ=environ)


def scan_file_cli(path: str, *, environ: dict[str, str] | None = None) -> dict[str, Any]:
    guard = create_guard(environ=dict(os.environ if environ is None else environ))
    outcome = secure_read_document(path, guard=guard)
    return {
        "decision": outcome.decision,
        "risk_score": outcome.risk_score,
        "reason": outcome.reason,
        "text_delivered": bool(outcome.text),
    }


def scan_text_cli(text: str, *, environ: dict[str, str] | None = None) -> dict[str, Any]:
    guard = create_guard(environ=dict(os.environ if environ is None else environ))
    outcome = mcp_scan_text(text, guard=guard)
    return {
        "decision": outcome.decision,
        "risk_score": outcome.risk_score,
        "reason": outcome.reason,
        "safe_to_use": outcome.safe_to_use,
    }