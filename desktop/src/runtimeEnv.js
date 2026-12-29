import { buildAgentVisibleEnv } from "./agentVisibleEnv.js";
import { writeActionGuardPolicyFile } from "./actionGuard.js";

/** Refresh signed control files on disk; agent subprocesses resolve paths locally. */
export function prepareGuardControlFiles(userData, userConfig) {
  writeActionGuardPolicyFile(userData, userConfig.actionGuard || {});
}

export function buildGuardEnv({ userConfig, userData, projectRoot }) {
  prepareGuardControlFiles(userData, userConfig);
  return buildAgentVisibleEnv({ projectRoot, userConfig });
}