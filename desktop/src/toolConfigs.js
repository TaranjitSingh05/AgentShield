import os from "node:os";
import path from "node:path";

export function cursorMcpConfigPath(homeDir = os.homedir()) {
  return path.join(homeDir, ".cursor", "mcp.json");
}

export function claudeDesktopConfigPath(appData = process.env.APPDATA || "") {
  if (!appData) return path.join(os.homedir(), "AppData", "Roaming", "Claude", "claude_desktop_config.json");
  return path.join(appData, "Claude", "claude_desktop_config.json");
}

function resolveApprovedDirsList(raw) {
  return String(raw || "")
    .split(path.delimiter)
    .map((piece) => piece.trim())
    .filter(Boolean)
    .map((dir) => path.resolve(dir))
    .join(path.delimiter);
}

export function buildToolServerEnv({ projectRoot, guardEnv }) {
  const root = path.resolve(projectRoot);
  const env = {
    PYTHONUNBUFFERED: "1",
    PYTHONPATH: root,
    AGENTSHIELD_APPROVED_DIRS: resolveApprovedDirsList(guardEnv.AGENTSHIELD_APPROVED_DIRS),
    AGENTSHIELD_MCP_AUDIT_LOG: path.resolve(String(guardEnv.AGENTSHIELD_MCP_AUDIT_LOG || "")),
    AGENTSHIELD_MCP_SESSION_LOG: path.resolve(String(guardEnv.AGENTSHIELD_MCP_SESSION_LOG || "")),
  };
  const timeout = String(guardEnv.AGENTSHIELD_SCAN_TIMEOUT || "").trim();
  if (timeout) env.AGENTSHIELD_SCAN_TIMEOUT = timeout;
  const urlFetch = String(guardEnv.AGENTSHIELD_MCP_URL_FETCH_ENABLED || "").trim();
  if (urlFetch) env.AGENTSHIELD_MCP_URL_FETCH_ENABLED = urlFetch;
  return env;
}

export function buildAgentshieldMcpServerEntry({ pythonPath, projectRoot, guardEnv }) {
  return {
    command: path.resolve(pythonPath),
    args: ["-m", "mcp_server"],
    cwd: path.resolve(projectRoot),
    env: buildToolServerEnv({ projectRoot, guardEnv }),
  };
}

export function buildToolConfigDocument(serverEntry) {
  return {
    mcpServers: {
      agentshield: serverEntry,
    },
  };
}

export function mergeToolConfig(existingText, serverEntry) {
  let document = {};
  const trimmed = String(existingText || "").trim();
  if (trimmed) {
    const parsed = JSON.parse(trimmed);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) document = parsed;
  }
  if (!document.mcpServers || typeof document.mcpServers !== "object" || Array.isArray(document.mcpServers)) {
    document.mcpServers = {};
  }
  document.mcpServers.agentshield = serverEntry;
  return `${JSON.stringify(document, null, 2)}\n`;
}