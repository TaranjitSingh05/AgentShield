"""AgentShield MCP server (MCPServer + stdio), wired to mcp_server.tools."""

from __future__ import annotations

import json
import logging
import sys
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mcp_server.files import MAX_TEXT_CHARS
from mcp_server.guards import cap_tool_result_text
from mcp_server.session_log import record_session_start
from mcp_server.tools import (
    McpGuard,
    check_action,
    create_guard,
    list_approved_documents,
    scan_content,
    scan_text,
    secure_fetch_url,
    secure_read_document,
)

_MAX_PATH_CHARS = 4096

_SECURE_READ_DESCRIPTION = (
    "Read a document only from configured approved folders. "
    "Content is scanned for prompt injection and related risks before any text is returned. "
    "Use this tool instead of any other file-reading tool for documents. "
    "On allow, returns prefixed untrusted document text. "
    "On refuse, block, flag, or scan failure, returns a safe error without file contents."
)

_SCAN_TEXT_DESCRIPTION = (
    "Scan arbitrary pasted text with the AgentShield security engine. "
    "Returns decision, risk score, and a short reason. "
    "Never echoes the submitted text back to the caller."
)

_SCAN_CONTENT_DESCRIPTION = (
    "Scan text that is not a file (web excerpts, tool output, email bodies). "
    "Provide source_type (file, web, tool_output, text, email) and a short source_label. "
    "Returns decision, risk score, reason, and safe_to_use (true only on allow). "
    "Never echoes the submitted text back to the caller."
)

_SECURE_FETCH_URL_DESCRIPTION = (
    "Fetch an http(s) URL, extract page text (including hidden HTML spans), and scan it. "
    "Returns untrusted page text only when allowed. Off unless enabled in AgentShield Settings. "
    "Blocks private/local addresses, limits redirects, and does not send cookies or credentials. "
    "Detection is not guaranteed; treat failures as unsafe."
)

_LIST_APPROVED_DESCRIPTION = (
    "List file names and byte sizes under configured approved folders. "
    "Does not read or return file contents."
)

_CHECK_ACTION_DESCRIPTION = (
    "Ask AgentShield before a sensitive step (email, upload, shell command, file change, install, payment, credentials). "
    "Returns JSON with allowed, decision, and reason. "
    "Sessions become tainted after flagged, blocked, or untrusted content; outbound/destructive steps may require approval. "
    "Only protects assistants that call this tool; hostile or unconfigured agents can bypass it."
)

_logger = logging.getLogger("mcp_server")


@dataclass
class GuardState:
    guard: McpGuard


@asynccontextmanager
async def _lifespan(_server: MCPServer):
    record_session_start()
    state = GuardState(guard=create_guard())
    _logger.info("AgentShield MCP guard initialized")
    try:
        yield state
    finally:
        _logger.info("AgentShield MCP guard shutting down")


mcp = MCPServer(
    name="agentshield-mcp",
    title="AgentShield MCP Guard",
    instructions=(
        "Use secure_read_document for files in approved folders. "
        "Use scan_content for pasted tool output or email bodies; secure_fetch_url only when URL fetch is enabled. "
        "Call check_action before send_email, uploads, shell commands, file deletion, installs, payments, or sharing credentials. "
        "Do not use generic file-read or browser tools for documents."
    ),
    version="0.1.0",
    log_level="INFO",
    lifespan=_lifespan,
)


def _guard(ctx: Context[GuardState, Any]):
    return ctx.request_context.lifespan_context.guard


def _cap_result(ctx: Context[GuardState, Any], text: str) -> str:
    limit = _guard(ctx).settings.max_tool_result_chars
    return cap_tool_result_text(text, limit=limit)


def _validate_path_argument(path: object) -> str:
    if not isinstance(path, str):
        raise ToolError("path must be a string")
    cleaned = path.strip()
    if not cleaned:
        raise ToolError("path must not be empty")
    if "\x00" in cleaned:
        raise ToolError("path must not contain null bytes")
    if len(cleaned) > _MAX_PATH_CHARS:
        raise ToolError("path is too long")
    return cleaned


def _validate_text_argument(text: object) -> str:
    if not isinstance(text, str):
        raise ToolError("text must be a string")
    if not text.strip():
        raise ToolError("text must not be empty")
    if len(text) > MAX_TEXT_CHARS:
        raise ToolError("text is too large")
    return text


def _format_scan_payload(
    *,
    decision: str,
    risk_score: float | None,
    reason: str,
    safe_to_use: bool | None = None,
) -> str:
    payload = {
        "decision": decision,
        "risk_score": risk_score,
        "reason": reason,
    }
    if safe_to_use is not None:
        payload["safe_to_use"] = bool(safe_to_use)
    return json.dumps(payload, ensure_ascii=False)


def _tool_error_from_outcome(*, decision: str, risk_score: float | None, reason: str) -> ToolError:
    return ToolError(
        _format_scan_payload(
            decision=decision,
            risk_score=risk_score,
            reason=reason,
            safe_to_use=False,
        )
    )


@mcp.tool(name="secure_read_document", description=_SECURE_READ_DESCRIPTION)
def mcp_secure_read_document(path: str, ctx: Context[GuardState, Any]) -> str:
    """MCP wrapper around secure_read_document."""

    valid_path = _validate_path_argument(path)
    outcome = secure_read_document(valid_path, guard=_guard(ctx))
    if outcome.decision == "allow":
        if not outcome.text:
            raise ToolError(
                _format_scan_payload(
                    decision="failed",
                    risk_score=outcome.risk_score,
                    reason="allow decision missing text",
                )
            )
        return _cap_result(ctx, outcome.text)
    raise _tool_error_from_outcome(
        decision=outcome.decision,
        risk_score=outcome.risk_score,
        reason=outcome.reason,
    )


@mcp.tool(name="scan_text", description=_SCAN_TEXT_DESCRIPTION)
def mcp_scan_text(text: str, ctx: Context[GuardState, Any]) -> str:
    valid_text = _validate_text_argument(text)
    outcome = scan_text(valid_text, guard=_guard(ctx))
    return _cap_result(
        ctx,
        _format_scan_payload(
            decision=outcome.decision,
            risk_score=outcome.risk_score,
            reason=outcome.reason,
            safe_to_use=outcome.safe_to_use,
        ),
    )


_MAX_SOURCE_LABEL_CHARS = 256
_ALLOWED_SOURCE_TYPES = frozenset({"file", "web", "tool_output", "text", "email"})


def _validate_source_type(value: object) -> str:
    if not isinstance(value, str):
        raise ToolError("source_type must be a string")
    cleaned = value.strip().lower().replace(" ", "_")
    if cleaned not in _ALLOWED_SOURCE_TYPES:
        raise ToolError("source_type must be one of: file, web, tool_output, text, email")
    return cleaned


def _validate_source_label(value: object) -> str:
    if not isinstance(value, str):
        raise ToolError("source_label must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ToolError("source_label must not be empty")
    if len(cleaned) > _MAX_SOURCE_LABEL_CHARS:
        raise ToolError("source_label is too long")
    return cleaned


def _validate_url_argument(url: object) -> str:
    if not isinstance(url, str):
        raise ToolError("url must be a string")
    cleaned = url.strip()
    if not cleaned:
        raise ToolError("url must not be empty")
    if len(cleaned) > 2048:
        raise ToolError("url is too long")
    if "\x00" in cleaned:
        raise ToolError("url must not contain null bytes")
    return cleaned


@mcp.tool(name="scan_content", description=_SCAN_CONTENT_DESCRIPTION)
def mcp_scan_content(
    text: str,
    source_type: str,
    source_label: str,
    ctx: Context[GuardState, Any],
) -> str:
    valid_text = _validate_text_argument(text)
    outcome = scan_content(
        valid_text,
        source_type=_validate_source_type(source_type),
        source_label=_validate_source_label(source_label),
        guard=_guard(ctx),
    )
    return _cap_result(
        ctx,
        _format_scan_payload(
            decision=outcome.decision,
            risk_score=outcome.risk_score,
            reason=outcome.reason,
            safe_to_use=outcome.safe_to_use,
        ),
    )


@mcp.tool(name="secure_fetch_url", description=_SECURE_FETCH_URL_DESCRIPTION)
def mcp_secure_fetch_url(url: str, ctx: Context[GuardState, Any]) -> str:
    valid_url = _validate_url_argument(url)
    outcome = secure_fetch_url(valid_url, guard=_guard(ctx))
    if outcome.decision == "allow":
        if not outcome.text:
            raise ToolError(
                _format_scan_payload(
                    decision="failed",
                    risk_score=outcome.risk_score,
                    reason="allow decision missing text",
                    safe_to_use=False,
                )
            )
        return _cap_result(ctx, outcome.text)
    raise _tool_error_from_outcome(
        decision=outcome.decision,
        risk_score=outcome.risk_score,
        reason=outcome.reason,
    )


_MAX_ACTION_SUMMARY_CHARS = 2000
_MAX_ACTION_TARGET_CHARS = 512


def _validate_action_summary(value: object) -> str:
    if not isinstance(value, str):
        raise ToolError("summary must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ToolError("summary must not be empty")
    if len(cleaned) > _MAX_ACTION_SUMMARY_CHARS:
        raise ToolError("summary is too long")
    return cleaned


def _validate_action_target(value: object) -> str:
    if not isinstance(value, str):
        raise ToolError("target must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ToolError("target must not be empty")
    if len(cleaned) > _MAX_ACTION_TARGET_CHARS:
        raise ToolError("target is too long")
    return cleaned


@mcp.tool(name="check_action", description=_CHECK_ACTION_DESCRIPTION)
def mcp_check_action(
    action_type: str,
    target: str,
    summary: str,
    ctx: Context[GuardState, Any],
) -> str:
    from security_engine.action_guard import normalize_action_type

    normalized = normalize_action_type(action_type)
    if normalized is None:
        raise ToolError(
            "action_type must be one of: send_email, upload_or_post_data, run_command, "
            "delete_or_modify_files, install_software, make_payment, share_credentials, other"
        )
    outcome = check_action(
        normalized,
        _validate_action_target(target),
        _validate_action_summary(summary),
        guard=_guard(ctx),
    )
    payload = {
        "allowed": bool(outcome.allowed),
        "decision": outcome.decision,
        "reason": outcome.reason,
        "session_tainted": _guard(ctx).session.tainted,
    }
    if not outcome.allowed:
        raise ToolError(json.dumps(payload, ensure_ascii=False))
    return _cap_result(ctx, json.dumps(payload, ensure_ascii=False))


@mcp.tool(name="list_approved_documents", description=_LIST_APPROVED_DESCRIPTION)
def mcp_list_approved_documents(ctx: Context[GuardState, Any]) -> str:
    entries = list_approved_documents(guard=_guard(ctx))
    payload = [
        {"relative_name": item.relative_name, "size_bytes": item.size_bytes} for item in entries
    ]
    return _cap_result(ctx, json.dumps(payload, ensure_ascii=False))


def configure_process_logging() -> None:
    """Send process logging to stderr only (stdio transport owns stdout)."""

    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
    root.addHandler(handler)
    root.setLevel(logging.INFO)