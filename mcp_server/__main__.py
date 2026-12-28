"""Run the AgentShield MCP server over stdio."""

from __future__ import annotations

from mcp_server.mcp_app import configure_process_logging, mcp


def main() -> None:
    configure_process_logging()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()