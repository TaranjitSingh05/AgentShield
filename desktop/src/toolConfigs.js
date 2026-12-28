import os from "node:os";
import path from "node:path";

export function cursorMcpConfigPath(homeDir = os.homedir()) {
  return path.join(homeDir, ".cursor", "mcp.json");
}

export function claudeDesktopConfigPath(appData = process.env.APPDATA || "") {
  if (!appData) return path.join(os.homedir(), "AppData", "Roaming", "Claude", "claude_desktop_config.json");
  return path.join(appData, "Claude", "claude_desktop_config.json");
}

export function buildAgentshieldMcpServerEntry({ pythonPath, projectRoot, guardEnv }) {
  return {
    command: path.resolve(pythonPath),
    args: ["-m", "mcp_server"],
    cwd: path.resolve(projectRoot),
    env: {
      AGENTSHIELD_APPROVED_DIRS: String(guardEnv.AGENTSHIELD_APPROVED_DIRS || ""),
      AGENTSHIELD_MCP_AUDIT_LOG: path.resolve(String(guardEnv.AGENTSHIELD_MCP_AUDIT_LOG || "")),
    },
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