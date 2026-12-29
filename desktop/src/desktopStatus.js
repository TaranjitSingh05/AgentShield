import { protectionPauseSummary, readProtectionPauseFile } from "./protectionPause.js";

export function trayStatusFromRuntime({ userData, serviceStatus }) {
  const pause = readProtectionPauseFile(userData);
  if (pause.paused) {
    const summary = protectionPauseSummary(pause);
    return { key: "paused", title: summary.label, caption: summary.caption };
  }
  const backend = serviceStatus?.backend;
  const backendDown =
    Boolean(backend) && !["running", "ready"].includes(String(backend.status || "").toLowerCase());
  const mcp = serviceStatus?.mcp;
  const mcpDown = mcp && mcp.status && !["ready", "checking"].includes(String(mcp.status).toLowerCase());
  if (backendDown || mcpDown) {
    return {
      key: "stopped",
      title: "Needs attention",
      caption: backendDown ? "Scan service is not running" : "MCP guard needs a look",
    };
  }
  if (mcp && String(mcp.status).toLowerCase() === "needs_attention") {
    return { key: "attention", title: "Needs attention", caption: "Connect your AI tools" };
  }
  return { key: "protected", title: "Protected", caption: "Checkpoint is on" };
}