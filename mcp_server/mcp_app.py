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
    create_guard,
    list_approved_documents,
    scan_text,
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

_LIST_APPROVED_DESCRIPTION = (
    "List file names and byte sizes under configured approved folders. "
    "Does not read or return file contents."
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
        "Do not use generic file-read tools for documents."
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


def _format_scan_payload(*, decision: str, risk_score: float | None, reason: str) -> str:
    payload = {
        "decision": decision,
        "risk_score": risk_score,
        "reason": reason,
    }
    return json.dumps(payload, ensure_ascii=False)


def _tool_error_from_outcome(*, decision: str, risk_score: float | None, reason: str) -> ToolError:
    return ToolError(_format_scan_payload(decision=decision, risk_score=risk_score, reason=reason))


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
        ),
    )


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