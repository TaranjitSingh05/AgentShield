import path from "node:path";
import {
  approvalsFilePath,
  denylistFilePath,
  policyFilePath,
  writeActionGuardPolicyFile,
} from "./actionGuard.js";
import { approvedDirsSnapshotPath } from "./controlIntegrity.js";
import { configPath } from "./userConfig.js";
import { protectionPauseFilePath } from "./protectionPause.js";

export function buildGuardEnv({ baseEnv, userConfig, userData }) {
  const approvedDirs = Array.isArray(userConfig.approvedDirs) ? userConfig.approvedDirs : [];
  writeActionGuardPolicyFile(userData, userConfig.actionGuard || {});
  return {
    ...baseEnv,
    AGENTSHIELD_APPROVED_DIRS: approvedDirs.join(path.delimiter),
    AGENTSHIELD_MCP_AUDIT_LOG: path.join(userData, "logs", "mcp_audit.log"),
    AGENTSHIELD_MCP_SESSION_LOG: path.join(userData, "logs", "mcp_session.log"),
    AGENTSHIELD_MCP_URL_FETCH_ENABLED: userConfig.mcpUrlFetchEnabled ? "1" : "0",
    AGENTSHIELD_ACTION_GUARD_POLICY_FILE: policyFilePath(userData),
    AGENTSHIELD_ACTION_APPROVALS_FILE: approvalsFilePath(userData),
    AGENTSHIELD_ACTION_DENYLIST_FILE: denylistFilePath(userData),
    AGENTSHIELD_HOOK_STATE_DIR: path.join(userData, "hook_state"),
    AGENTSHIELD_PROTECTION_PAUSE_FILE: protectionPauseFilePath(userData),
    AGENTSHIELD_USER_CONFIG_FILE: configPath(userData),
    AGENTSHIELD_APPROVED_DIRS_SNAPSHOT: approvedDirsSnapshotPath(userData),
    AGENTSHIELD_INSTANCE_DIR: path.join(userData, "instance"),
  };
}