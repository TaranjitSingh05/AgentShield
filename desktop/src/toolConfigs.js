import os from "node:os";
import path from "node:path";

export function cursorMcpConfigPath(homeDir = os.homedir()) {
  return path.join(homeDir, ".cursor", "mcp.json");
}

export function claudeDesktopConfigPath(appData = process.env.APPDATA || "") {
  if (!appData) return path.join(os.homedir(), "AppData", "Roaming", "Claude", "claude_desktop_config.json");
  return path.join(appData, "Claude", "claude_desktop_config.json");
}

export function buildToolServerEnv({ projectRoot, agentVisibleEnv }) {
  const root = path.resolve(projectRoot);
  const env = {
    PYTHONUNBUFFERED: "1",
    PYTHONPATH: root,
    ...agentVisibleEnv,
  };
  const timeout = String(agentVisibleEnv?.AGENTSHIELD_SCAN_TIMEOUT || "").trim();
  if (timeout) env.AGENTSHIELD_SCAN_TIMEOUT = timeout;
  return env;
}

export function buildAgentshieldMcpServerEntry({ pythonPath, projectRoot, guardEnv }) {
  return {
    command: path.resolve(pythonPath),
    args: ["-m", "mcp_server"],
    cwd: path.resolve(projectRoot),
    env: buildToolServerEnv({ projectRoot, agentVisibleEnv: guardEnv }),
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

export function withMcpClientId(agentVisibleEnv, clientId) {
  const id = String(clientId || "").trim();
  if (!id) return { ...agentVisibleEnv };
  return { ...agentVisibleEnv, AGENTSHIELD_MCP_CLIENT_ID: id };
}

export function parseToolConfigDocument(existingText) {
  const trimmed = String(existingText || "").trim();
  if (!trimmed) return { document: {}, parseError: "" };
  try {
    const parsed = JSON.parse(trimmed);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { document: {}, parseError: "The config file is not a JSON object." };
    }
    return { document: parsed, parseError: "" };
  } catch {
    return { document: {}, parseError: "The config file contains invalid JSON." };
  }
}

export function removeAgentshieldFromConfig(existingText) {
  const { document, parseError } = parseToolConfigDocument(existingText);
  if (parseError) throw new Error(parseError);
  if (!document.mcpServers || typeof document.mcpServers !== "object") {
    return trimmedOrEmpty(existingText);
  }
  if (!document.mcpServers.agentshield) {
    return trimmedOrEmpty(existingText);
  }
  const nextServers = { ...document.mcpServers };
  delete nextServers.agentshield;
  if (Object.keys(nextServers).length === 0) {
    delete document.mcpServers;
  } else {
    document.mcpServers = nextServers;
  }
  if (Object.keys(document).length === 0) return "{}\n";
  return `${JSON.stringify(document, null, 2)}\n`;
}

function trimmedOrEmpty(existingText) {
  const trimmed = String(existingText || "").trim();
  return trimmed ? `${trimmed}\n` : "{}\n";
}

export function normalizeServerEntry(entry) {
  if (!entry || typeof entry !== "object") return null;
  const command = String(entry.command || "").trim();
  if (!command) return null;
  const args = Array.isArray(entry.args) ? entry.args.map((item) => String(item)) : [];
  const cwd = entry.cwd ? path.resolve(String(entry.cwd)) : "";
  const env =
    entry.env && typeof entry.env === "object" && !Array.isArray(entry.env)
      ? Object.fromEntries(
          Object.entries(entry.env)
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([key, value]) => [key, String(value)]),
        )
      : {};
  return {
    command: path.resolve(command),
    args,
    cwd,
    env,
  };
}

export function serverEntriesMatch(expected, actual) {
  const left = normalizeServerEntry(expected);
  const right = normalizeServerEntry(actual);
  if (!left || !right) return false;
  return (
    left.command === right.command &&
    left.cwd === right.cwd &&
    JSON.stringify(left.args) === JSON.stringify(right.args) &&
    JSON.stringify(left.env) === JSON.stringify(right.env)
  );
}

export function listRiskyMcpServerNames(document) {
  const servers = document?.mcpServers;
  if (!servers || typeof servers !== "object" || Array.isArray(servers)) return [];
  const risky = [];
  const patterns = /filesystem|file|shell|browser|puppeteer|playwright|fetch|github/i;
  for (const [name, entry] of Object.entries(servers)) {
    if (name === "agentshield") continue;
    const label = `${name} ${JSON.stringify(entry || {})}`;
    if (patterns.test(label)) risky.push(name);
  }
  return risky;
}