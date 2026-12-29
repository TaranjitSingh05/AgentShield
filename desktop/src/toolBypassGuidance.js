/**
 * Official documentation links for restricting native tools that can bypass AgentShield.
 * Verify URLs periodically; do not invent settings that are not documented.
 */

export const TOOL_BYPASS_GUIDANCE = {
  cursor: {
    summary:
      "Cursor can still read workspace files, edit files, run terminal commands, and use other MCP servers without going through AgentShield.",
    steps: [
      "Use Run Modes and MCP allowlists so only the agentshield MCP tools can run without extra paths — see Agent security.",
      "Hide sensitive paths with .cursorignore (not a hard boundary; terminal and MCP tools can still reach around it).",
      "For deterministic blocks, use hooks: preToolUse / beforeReadFile / beforeMCPExecution with failClosed where documented.",
      "Disable or toggle off MCP servers that expose raw filesystem, browser, or shell access.",
    ],
    docLinks: [
      {
        label: "Agent security (first-party tools, MCP approval)",
        url: "https://cursor.com/docs/agent/security",
      },
      {
        label: "Cursor hooks reference",
        url: "https://cursor.com/docs/agent/hooks",
      },
    ],
  },
  claude_desktop: {
    summary:
      "Claude Desktop can load other MCP servers, extensions, and connectors that read files or run commands on your PC.",
    steps: [
      "In Settings, review Connectors / Extensions and remove or disable filesystem, shell, or browser MCP servers you do not need.",
      "After editing claude_desktop_config.json, fully quit Claude Desktop and reopen so only intended servers load.",
      "On managed plans, admins can restrict local MCP and extensions via configuration keys such as isLocalDevMcpEnabled.",
      "Prefer AgentShield secure_read_document for documents; do not keep a parallel filesystem MCP pointed at the same folders.",
    ],
    docLinks: [
      {
        label: "Connect local MCP servers (config file location)",
        url: "https://modelcontextprotocol.io/docs/develop/connect-local-servers",
      },
      {
        label: "Claude Desktop extensions and local MCP",
        url: "https://claude.com/docs/third-party/claude-desktop/extensions",
      },
      {
        label: "Claude Desktop managed configuration reference",
        url: "https://claude.com/docs/third-party/claude-desktop/configuration",
      },
    ],
  },
  claude_code: {
    summary:
      "Claude Code still has native Read, Bash, WebFetch, and other tools. Hooks and deny rules reduce risk but do not cover every path (for example @ file mentions).",
    steps: [
      "Add permissions.deny rules for tools you want removed entirely, such as Read or Bash, in ~/.claude/settings.json — see Configure permissions.",
      "Keep AgentShield hooks installed with onFailure: block (Repair if matchers or commands changed).",
      "Block sensitive paths with Read(./.env) style rules and consider permissions.blockReadsOutsideWorkingDirectories.",
      "For @ mentions without Read, follow Claude Code docs (for example CLAUDE_CODE_DISABLE_FILE_MENTIONS where supported).",
    ],
    docLinks: [
      {
        label: "Configure permissions",
        url: "https://code.claude.com/docs/en/permissions",
      },
      {
        label: "Claude Code settings",
        url: "https://code.claude.com/docs/en/settings",
      },
      {
        label: "Claude Code hooks",
        url: "https://code.claude.com/docs/en/hooks",
      },
    ],
  },
};

export function bypassGuidanceFor(toolId) {
  return TOOL_BYPASS_GUIDANCE[toolId] || null;
}