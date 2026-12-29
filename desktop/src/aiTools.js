import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { buildAgentVisibleEnv } from "./agentVisibleEnv.js";
import { backupConfigFile, writeConfigFile } from "./configWriter.js";
import {
  assessClaudeCodeHooks,
  claudeCodeHooksInstalled,
  claudeCodeSettingsPath,
  mergeClaudeCodeHooks,
  removeClaudeCodeHooks,
} from "./claudeCodeHooks.js";
import { clearToolApplied, loadConnectState, markToolApplied } from "./connectState.js";
import { readLastSeenByClient } from "./mcpAuditReader.js";
import { runMcpHealthProbe } from "./mcpHealth.js";
import { bypassGuidanceFor } from "./toolBypassGuidance.js";
import {
  buildAgentshieldMcpServerEntry,
  buildToolConfigDocument,
  claudeDesktopConfigPath,
  cursorMcpConfigPath,
  listRiskyMcpServerNames,
  mergeToolConfig,
  parseToolConfigDocument,
  removeAgentshieldFromConfig,
  serverEntriesMatch,
  withMcpClientId,
} from "./toolConfigs.js";
import { mcpLogPaths } from "./userDataPaths.js";

export const TOOL_STATUS = {
  NOT_INSTALLED: "not_installed",
  NOT_CONNECTED: "not_connected",
  CONNECTED: "connected",
  NEEDS_RESTART: "needs_restart",
};

export function formatConnectError(code, detail = "") {
  const messages = {
    parse_error: {
      message: "The config file has invalid JSON, so AgentShield could not update it.",
      fix: "Open the file in a text editor, fix the syntax (commas and brackets), or restore a .agentshield-backup copy.",
    },
    permission_denied: {
      message: "AgentShield could not write to the config file.",
      fix: "Close the other app that may have the file open, then try again. On Windows, run AgentShield as your normal user (not elevated).",
    },
    not_installed: {
      message: "That app does not appear to be installed on this PC.",
      fix: "Install the app first, then return here to connect AgentShield.",
    },
    probe_failed: {
      message: "The connection test did not pass.",
      fix: "Finish setup, choose approved folders, then run Test connection again. If you just connected, restart the AI app and retry.",
    },
    hooks_unhealthy: {
      message: "Claude Code hooks are present but do not match the expected AgentShield entry.",
      fix: 'Click Repair to rewrite the hook block, then use Claude Code again or restart it if tools still look stale.',
    },
  };
  const entry = messages[code] || {
    message: detail || "Something went wrong.",
    fix: "Try again. If it keeps failing, use Repair or restore from a .agentshield-backup file.",
  };
  return {
    code,
    message: entry.message,
    fix: entry.fix,
    detail: detail || "",
  };
}

function pathsForTool(toolId, env = process.env) {
  if (toolId === "cursor") {
    return { configPath: cursorMcpConfigPath(), kind: "mcp", target: "cursor", clientId: "cursor" };
  }
  if (toolId === "claude_desktop") {
    return {
      configPath: claudeDesktopConfigPath(env.APPDATA),
      kind: "mcp",
      target: "claude",
      clientId: "claude_desktop",
    };
  }
  if (toolId === "claude_code") {
    return { configPath: claudeCodeSettingsPath(), kind: "hooks", clientId: "claude_code" };
  }
  return null;
}

export function detectToolInstalled(toolId, options = {}) {
  const home = options.homeDir || os.homedir();
  const localAppData = options.localAppData || process.env.LOCALAPPDATA || "";
  const appData = options.appData || process.env.APPDATA || "";

  if (toolId === "cursor") {
    const exeCandidates = [
      path.join(localAppData, "Programs", "cursor", "Cursor.exe"),
      path.join(localAppData, "cursor", "Cursor.exe"),
    ];
    if (exeCandidates.some((candidate) => fs.existsSync(candidate))) return true;
    return fs.existsSync(path.join(home, ".cursor"));
  }

  if (toolId === "claude_desktop") {
    const exeCandidates = [
      path.join(localAppData, "AnthropicClaude", "claude.exe"),
      path.join(localAppData, "Programs", "Claude", "Claude.exe"),
    ];
    if (exeCandidates.some((candidate) => fs.existsSync(candidate))) return true;
    return fs.existsSync(path.join(appData, "Claude"));
  }

  if (toolId === "claude_code") {
    if (fs.existsSync(path.join(home, ".claude"))) return true;
    const pathEnv = String(process.env.PATH || "");
    for (const segment of pathEnv.split(path.delimiter)) {
      const trimmed = segment.trim();
      if (!trimmed) continue;
      const cli = path.join(trimmed, process.platform === "win32" ? "claude.cmd" : "claude");
      const cliAlt = path.join(trimmed, "claude");
      if (fs.existsSync(cli) || fs.existsSync(cliAlt)) return true;
    }
    return false;
  }

  return false;
}

export function buildExpectedServerEntry(ctx, clientId) {
  const visible = buildAgentVisibleEnv({
    projectRoot: ctx.projectRoot,
    userConfig: ctx.userConfig,
  });
  return buildAgentshieldMcpServerEntry({
    pythonPath: ctx.pythonPath,
    projectRoot: ctx.projectRoot,
    guardEnv: withMcpClientId(visible, clientId),
  });
}

function readConfigText(configPath) {
  if (!fs.existsSync(configPath)) return "";
  try {
    return fs.readFileSync(configPath, "utf8");
  } catch (error) {
    throw Object.assign(new Error("permission_denied"), { cause: error });
  }
}

function writeConfigSafe(configPath, text) {
  try {
    const backup = backupConfigFile(configPath);
    writeConfigFile(configPath, text);
    return backup;
  } catch (error) {
    throw Object.assign(new Error("permission_denied"), { cause: error });
  }
}

export function assessMcpTool(toolId, ctx) {
  const meta = pathsForTool(toolId);
  if (!meta || meta.kind !== "mcp") return null;
  const { configPath, clientId } = meta;
  const existing = readConfigText(configPath);
  const { document, parseError } = parseToolConfigDocument(existing);
  const expected = buildExpectedServerEntry(ctx, clientId);
  const entry = document?.mcpServers?.agentshield;
  const installed = Boolean(entry);
  const matches = installed && serverEntriesMatch(expected, entry);
  return {
    configPath,
    exists: Boolean(existing.trim()),
    parseError,
    installed,
    matches,
    expected,
    document,
    riskyServers: listRiskyMcpServerNames(document),
  };
}

export function assessHooksTool(ctx, hookOptions) {
  const configPath = claudeCodeSettingsPath();
  const existing = readConfigText(configPath);
  const { parseError } = parseToolConfigDocument(existing);
  const status = assessClaudeCodeHooks(existing, hookOptions);
  return {
    configPath,
    exists: Boolean(existing.trim()),
    parseError,
    installed: status.installed,
    matches: status.ok,
    issue: status.issue || "",
  };
}

export function resolveToolStatus({
  toolId,
  installedApp,
  configured,
  configHealthy,
  lastSeenAt,
  appliedAt,
}) {
  if (!installedApp) return TOOL_STATUS.NOT_INSTALLED;
  if (!configured) return TOOL_STATUS.NOT_CONNECTED;
  if (!configHealthy) return TOOL_STATUS.NOT_CONNECTED;
  if (appliedAt && (!lastSeenAt || lastSeenAt < appliedAt)) {
    return TOOL_STATUS.NEEDS_RESTART;
  }
  if (!lastSeenAt && appliedAt) return TOOL_STATUS.NEEDS_RESTART;
  return TOOL_STATUS.CONNECTED;
}

export function describeToolCard(toolId, ctx, hookOptions) {
  const meta = pathsForTool(toolId);
  if (!meta) return null;
  const installedApp = detectToolInstalled(toolId, ctx.detectOptions);
  const connectState = loadConnectState(ctx.userData);
  const appliedAt = connectState.appliedAt[toolId] || null;
  const logs = mcpLogPaths(ctx.userData);
  const lastSeenMap = readLastSeenByClient(logs.sessionLogPath);
  const lastSeenAt = lastSeenMap[meta.clientId] || null;

  let assessment;
  if (meta.kind === "mcp") {
    assessment = assessMcpTool(toolId, ctx);
  } else {
    assessment = assessHooksTool(ctx, hookOptions);
  }

  const configured = Boolean(assessment?.installed);
  const configHealthy = Boolean(assessment?.matches);
  const status = resolveToolStatus({
    toolId,
    installedApp,
    configured,
    configHealthy,
    lastSeenAt,
    appliedAt,
  });

  const bypass = bypassGuidanceFor(toolId);
  const restartHint =
    toolId === "cursor"
      ? "Fully quit Cursor (File → Exit) and reopen it so the MCP server list reloads."
      : toolId === "claude_desktop"
        ? "Fully quit Claude Desktop and reopen it so claude_desktop_config.json is reloaded."
        : "Restart Claude Code or start a new session so updated hooks load.";

  return {
    id: toolId,
    name:
      toolId === "cursor" ? "Cursor" : toolId === "claude_desktop" ? "Claude Desktop" : "Claude Code",
    status,
    statusLabel: statusLabel(status),
    installedApp,
    configPath: assessment.configPath,
    configExists: assessment.exists,
    configHealthy,
    configured,
    parseError: assessment.parseError || "",
    hookIssue: assessment.issue || "",
    lastSeenAt,
    appliedAt,
    restartHint,
    riskyServers: assessment.riskyServers || [],
    bypass,
    repairNeeded: configured && !configHealthy,
  };
}

function statusLabel(status) {
  switch (status) {
    case TOOL_STATUS.NOT_INSTALLED:
      return "Not installed";
    case TOOL_STATUS.NOT_CONNECTED:
      return "Not connected";
    case TOOL_STATUS.CONNECTED:
      return "Connected";
    case TOOL_STATUS.NEEDS_RESTART:
      return "Needs restart";
    default:
      return status;
  }
}

export function listAiToolCards(ctx, hookOptions) {
  return ["cursor", "claude_desktop", "claude_code"].map((toolId) =>
    describeToolCard(toolId, ctx, hookOptions),
  );
}

export function previewAiToolConnect(toolId, ctx, hookOptions) {
  const meta = pathsForTool(toolId);
  if (!meta) return { ok: false, ...formatConnectError("unknown", "Unknown tool.") };
  if (!detectToolInstalled(toolId, ctx.detectOptions)) {
    return { ok: false, ...formatConnectError("not_installed") };
  }

  try {
    if (meta.kind === "mcp") {
      const assessment = assessMcpTool(toolId, ctx);
      if (assessment.parseError) {
        return { ok: false, ...formatConnectError("parse_error", assessment.parseError) };
      }
      const text = assessment.exists
        ? mergeToolConfig(readConfigText(assessment.configPath), assessment.expected)
        : `${JSON.stringify(buildToolConfigDocument(assessment.expected), null, 2)}\n`;
      return {
        ok: true,
        toolId,
        configPath: assessment.configPath,
        exists: assessment.exists,
        text,
        restartHint: describeToolCard(toolId, ctx, hookOptions).restartHint,
      };
    }

    const configPath = claudeCodeSettingsPath();
    const existing = readConfigText(configPath);
    if (parseToolConfigDocument(existing).parseError) {
      return { ok: false, ...formatConnectError("parse_error") };
    }
    const hookEnv = withMcpClientId(hookOptions.hookEnv || hookOptions.guardEnv || {}, meta.clientId);
    const text = mergeClaudeCodeHooks(existing, { ...hookOptions, hookEnv });
    return {
      ok: true,
      toolId,
      configPath,
      exists: Boolean(existing.trim()),
      text,
      restartHint: describeToolCard(toolId, ctx, hookOptions).restartHint,
    };
  } catch (error) {
    if (error instanceof Error && error.message === "permission_denied") {
      return { ok: false, ...formatConnectError("permission_denied") };
    }
    throw error;
  }
}

export function connectAiTool(toolId, ctx, hookOptions) {
  const preview = previewAiToolConnect(toolId, ctx, hookOptions);
  if (!preview.ok) return preview;
  try {
    const backupPath = writeConfigSafe(preview.configPath, preview.text);
    markToolApplied(ctx.userData, toolId);
    return {
      ok: true,
      toolId,
      configPath: preview.configPath,
      backupPath,
      restartHint: preview.restartHint,
      message: `AgentShield was added to ${preview.configPath}. Restart that app before testing.`,
    };
  } catch (error) {
    if (error instanceof Error && error.message === "permission_denied") {
      return { ok: false, ...formatConnectError("permission_denied") };
    }
    throw error;
  }
}

export function disconnectAiTool(toolId, ctx, hookOptions) {
  const meta = pathsForTool(toolId);
  if (!meta) return { ok: false, ...formatConnectError("unknown") };

  try {
    const configPath = meta.kind === "mcp" ? assessMcpTool(toolId, ctx).configPath : claudeCodeSettingsPath();
    const existing = readConfigText(configPath);
    if (parseToolConfigDocument(existing).parseError) {
      return { ok: false, ...formatConnectError("parse_error") };
    }

    let next;
    let removed = false;
    if (meta.kind === "mcp") {
      if (!parseToolConfigDocument(existing).document?.mcpServers?.agentshield) {
        return { ok: true, removed: false, configPath };
      }
      next = removeAgentshieldFromConfig(existing);
      removed = true;
    } else {
      if (!claudeCodeHooksInstalled(existing)) {
        return { ok: true, removed: false, configPath };
      }
      next = removeClaudeCodeHooks(existing);
      removed = true;
    }

    const backupPath = writeConfigSafe(configPath, next);
    clearToolApplied(ctx.userData, toolId);
    return {
      ok: true,
      removed,
      configPath,
      backupPath,
      restartHint: describeToolCard(toolId, ctx, hookOptions).restartHint,
    };
  } catch (error) {
    if (error instanceof Error && error.message === "permission_denied") {
      return { ok: false, ...formatConnectError("permission_denied") };
    }
    throw error;
  }
}

export function repairAiTool(toolId, ctx, hookOptions) {
  return connectAiTool(toolId, ctx, hookOptions);
}

export async function testAiToolConnection(toolId, ctx, hookOptions) {
  const meta = pathsForTool(toolId);
  if (!meta) return { ok: false, ...formatConnectError("unknown") };

  if (toolId === "claude_code") {
    const assessment = assessHooksTool(ctx, hookOptions);
    if (!assessment.installed) {
      return {
        ok: false,
        ...formatConnectError("probe_failed", "Connect Claude Code hooks first."),
      };
    }
    if (!assessment.matches) {
      return { ok: false, ...formatConnectError("hooks_unhealthy", assessment.issue) };
    }
    return {
      ok: true,
      message: "Claude Code hooks look correctly installed. Use Read or WebFetch in Claude Code to exercise the hook.",
      checks: { hooks_installed: true, hooks_healthy: true },
      tools: [],
    };
  }

  const visible = buildAgentVisibleEnv({
    projectRoot: ctx.projectRoot,
    userConfig: ctx.userConfig,
  });
  const env = withMcpClientId(visible, meta.clientId);
  const probe = await runMcpHealthProbe({
    pythonPath: ctx.pythonPath,
    projectRoot: ctx.projectRoot,
    env,
    isolatedRuntime: ctx.isolatedRuntime,
    spawnImpl: ctx.spawnImpl,
  });

  if (!probe.ok) {
    return {
      ok: false,
      ...formatConnectError("probe_failed", probe.error || ""),
      checks: probe.checks,
      tools: probe.tools,
    };
  }

  return {
    ok: true,
    message: `Connection test passed. Listed ${probe.tools?.length || 0} tools and ran a sample scan (${probe.scanDecision || "ok"}).`,
    checks: probe.checks,
    tools: probe.tools,
    scanDecision: probe.scanDecision,
  };
}