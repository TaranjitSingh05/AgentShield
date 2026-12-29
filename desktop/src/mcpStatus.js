import { readLastMcpActivity } from "./mcpAuditReader.js";
import { mcpLogPaths } from "./userDataPaths.js";
import {
  MCP_READY_DETAIL,
  runMcpHealthProbe,
  validateApprovedDirs,
} from "./mcpHealth.js";
import { markError, markReady, markChecking } from "./serviceState.js";

export function buildMcpServiceSnapshot({
  userConfig,
  guardEnv,
  probeResult,
  activity,
}) {
  const approvedDirs = Array.isArray(userConfig.approvedDirs) ? userConfig.approvedDirs : [];
  const { valid, issues } = validateApprovedDirs(approvedDirs);
  const lastConnectedAt = activity?.lastConnectedAt ?? null;
  const recentScans = activity?.recentScans ?? [];

  if (!userConfig.setupComplete) {
    return markReady("mcp", {}, "Finish setup and choose approved folders.", {
      lastConnectedAt,
      recentScans,
      checks: { setupComplete: false },
    }).mcp;
  }

  if (!valid.length) {
    const detail = issues.length
      ? issues.join(" ")
      : "Choose at least one approved folder your assistant may read.";
    return markError("mcp", {}, detail, {
      lastConnectedAt,
      recentScans,
      checks: { approvedDirs: false },
    }).mcp;
  }

  if (issues.length) {
    return markError("mcp", {}, issues.join(" "), {
      lastConnectedAt,
      recentScans,
      checks: { approvedDirs: false },
    }).mcp;
  }

  if (!probeResult?.ok) {
    const reason =
      probeResult?.error ||
      "The MCP guard health check did not pass. Open Connect and run the MCP probe.";
    return markError("mcp", {}, reason, {
      lastConnectedAt,
      recentScans,
      checks: { ...(probeResult?.checks || {}), probe: false },
    }).mcp;
  }

  return markReady("mcp", {}, MCP_READY_DETAIL, {
    lastConnectedAt,
    recentScans,
    checks: { ...(probeResult.checks || {}), approvedDirs: true, probe: true },
  }).mcp;
}

export async function evaluateMcpStatus({
  userConfig,
  guardEnv,
  userData,
  pythonPath,
  projectRoot,
  isolatedRuntime,
  spawnImpl,
}) {
  const logs = mcpLogPaths(userData);
  const activity = readLastMcpActivity({
    auditLogPath: logs.auditLogPath,
    sessionLogPath: logs.sessionLogPath,
  });

  const approvedDirs = Array.isArray(userConfig.approvedDirs) ? userConfig.approvedDirs : [];
  const { valid } = validateApprovedDirs(approvedDirs);
  let probeResult = { ok: false, checks: {} };

  if (userConfig.setupComplete && valid.length) {
    probeResult = await runMcpHealthProbe({
      pythonPath,
      projectRoot,
      env: guardEnv,
      isolatedRuntime,
      spawnImpl,
    });
  }

  return buildMcpServiceSnapshot({
    userConfig,
    guardEnv,
    probeResult,
    activity,
  });
}

export function checkingMcpStatus() {
  return markChecking("mcp", {}, "Checking MCP guard…").mcp;
}