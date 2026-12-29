import path from "node:path";
import { USER_DATA_DIR_ENV } from "./userDataPaths.js";

/** Keys allowed on MCP / Claude Code hook child processes (must match agentshield_paths.py). */
export const AGENT_VISIBLE_ENV_VARS = new Set([
  "PYTHONUNBUFFERED",
  "PYTHONPATH",
  "PYTHONNOUSERSITE",
  "AGENTSHIELD_APPROVED_DIRS",
  "AGENTSHIELD_SCAN_TIMEOUT",
  "AGENTSHIELD_FLAG_REQUIRES_APPROVAL",
  "AGENTSHIELD_MAX_FILE_BYTES",
  "AGENTSHIELD_MCP_MAX_TOOL_RESULT_CHARS",
  "AGENTSHIELD_MCP_MAX_CONCURRENT_SCANS",
  "AGENTSHIELD_MCP_MAX_LIST_FILES",
  "AGENTSHIELD_MCP_URL_FETCH_ENABLED",
  "AGENTSHIELD_MCP_URL_FETCH_MAX_BYTES",
  "AGENTSHIELD_MCP_URL_FETCH_TIMEOUT",
  "AGENTSHIELD_MCP_URL_FETCH_MAX_REDIRECTS",
  "AGENTSHIELD_MCP_CLIENT_ID",
]);

const CONTROL_PATH_ENV_VARS = new Set([
  USER_DATA_DIR_ENV,
  "AGENTSHIELD_PROTECTION_PAUSE_FILE",
  "AGENTSHIELD_ACTION_GUARD_POLICY_FILE",
  "AGENTSHIELD_ACTION_DENYLIST_FILE",
  "AGENTSHIELD_ACTION_APPROVALS_FILE",
  "AGENTSHIELD_HOOK_STATE_DIR",
  "AGENTSHIELD_USER_CONFIG_FILE",
  "AGENTSHIELD_APPROVED_DIRS_SNAPSHOT",
  "AGENTSHIELD_INSTANCE_DIR",
  "AGENTSHIELD_MCP_AUDIT_LOG",
  "AGENTSHIELD_MCP_SESSION_LOG",
  "AGENTSHIELD_CONTROL_SECRET_FILE",
]);

const CONTROL_BASENAMES = [
  "control_secret",
  "credentials.json",
  "protection_pause.json",
  "action_guard_policy.json",
  "action_guard_denylist.json",
  "action_approvals.json",
  "approved_dirs.snapshot.json",
];

export function buildAgentVisibleEnv({ projectRoot, userConfig }) {
  const env = {
    PYTHONUNBUFFERED: "1",
    PYTHONPATH: path.resolve(projectRoot),
    AGENTSHIELD_MCP_URL_FETCH_ENABLED: userConfig?.mcpUrlFetchEnabled ? "1" : "0",
  };
  const approved = Array.isArray(userConfig?.approvedDirs) ? userConfig.approvedDirs : [];
  if (approved.length) {
    env.AGENTSHIELD_APPROVED_DIRS = approved.map((dir) => path.resolve(String(dir))).join(path.delimiter);
  }
  return env;
}

export function validateAgentVisibleEnv(env, userData) {
  const violations = [];
  const userRoot = path.resolve(String(userData || "")).toLowerCase();
  const secretMarker = path.join(userRoot, "control_secret").toLowerCase();

  for (const key of Object.keys(env || {})) {
    if (!key.startsWith("AGENTSHIELD_")) continue;
    if (CONTROL_PATH_ENV_VARS.has(key)) {
      violations.push(`${key} must not appear in agent-visible environment`);
      continue;
    }
    if (!AGENT_VISIBLE_ENV_VARS.has(key)) {
      violations.push(`${key} is not an allowed agent-visible AgentShield variable`);
    }
  }

  for (const [key, value] of Object.entries(env || {})) {
    const text = String(value || "");
    if (!text) continue;
    const lowered = text.toLowerCase();
    if (userRoot && lowered.includes(userRoot)) {
      violations.push(`${key} reveals the AgentShield user data directory`);
    }
    if (secretMarker && lowered.includes(secretMarker)) {
      violations.push(`${key} reveals the control secret location`);
    }
    if (key.startsWith("AGENTSHIELD_")) {
      for (const basename of CONTROL_BASENAMES) {
        if (lowered.includes(basename)) {
          violations.push(`${key} may reveal a protected control file name (${basename})`);
        }
      }
    }
  }
  return violations;
}