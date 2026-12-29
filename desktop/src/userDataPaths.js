import os from "node:os";
import path from "node:path";

export const APP_NAME = "AgentShield";
export const USER_DATA_DIR_ENV = "AGENTSHIELD_USER_DATA_DIR";

export function defaultUserDataDir(
  env = process.env,
  homedir = os.homedir(),
  platform = process.platform,
) {
  const override = String(env[USER_DATA_DIR_ENV] || "").trim();
  if (override) return path.resolve(override);
  if (platform === "win32") {
    const appData = env.APPDATA || path.join(homedir, "AppData", "Roaming");
    return path.join(appData, APP_NAME);
  }
  if (platform === "darwin") {
    return path.join(homedir, "Library", "Application Support", APP_NAME);
  }
  const xdg = env.XDG_CONFIG_HOME || path.join(homedir, ".config");
  return path.join(xdg, APP_NAME);
}

export function mcpLogPaths(userData) {
  return {
    auditLogPath: path.join(userData, "logs", "mcp_audit.log"),
    sessionLogPath: path.join(userData, "logs", "mcp_session.log"),
  };
}