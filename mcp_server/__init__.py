"""AgentShield MCP guard server (stdio MCP in front of scanned file access)."""

from mcp_server.tools import (
    ApprovedFileEntry,
    McpGuard,
    ScanTextOutcome,
    SecureReadOutcome,
    create_guard,
    list_approved_documents,
    scan_text,
    secure_read_document,
)

__all__ = [
    "ApprovedFileEntry",
    "McpGuard",
    "ScanTextOutcome",
    "SecureReadOutcome",
    "create_guard",
    "list_approved_documents",
    "scan_text",
    "secure_read_document",
]