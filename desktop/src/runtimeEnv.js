import path from "node:path";

export function buildGuardEnv({ baseEnv, userConfig, userData }) {
  const approvedDirs = Array.isArray(userConfig.approvedDirs) ? userConfig.approvedDirs : [];
  return {
    ...baseEnv,
    AGENTSHIELD_APPROVED_DIRS: approvedDirs.join(path.delimiter),
    AGENTSHIELD_MCP_AUDIT_LOG: path.join(userData, "logs", "mcp_audit.log"),
    AGENTSHIELD_MCP_SESSION_LOG: path.join(userData, "logs", "mcp_session.log"),
    AGENTSHIELD_MCP_URL_FETCH_ENABLED: userConfig.mcpUrlFetchEnabled ? "1" : "0",
  };
}