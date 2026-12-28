import assert from "node:assert/strict";
import test from "node:test";
import { MCP_READY_DETAIL } from "../src/mcpHealth.js";
import { buildMcpServiceSnapshot } from "../src/mcpStatus.js";

test("buildMcpServiceSnapshot reports ready when probe and folders pass", () => {
  const snapshot = buildMcpServiceSnapshot({
    userConfig: { setupComplete: true, approvedDirs: [process.cwd()] },
    guardEnv: {},
    probeResult: {
      ok: true,
      checks: { stdio_connect: true, tools_listed: true, self_test_scan: true },
    },
    activity: { lastConnectedAt: "2026-01-01T00:00:00Z", recentScans: [] },
  });
  assert.equal(snapshot.status, "ready");
  assert.equal(snapshot.detail, MCP_READY_DETAIL);
  assert.equal(snapshot.checks.probe, true);
});

test("buildMcpServiceSnapshot errors when approved folder missing", () => {
  const snapshot = buildMcpServiceSnapshot({
    userConfig: { setupComplete: true, approvedDirs: ["C:\\missing-folder-xyz"] },
    guardEnv: {},
    probeResult: { ok: false, checks: {} },
    activity: { lastConnectedAt: null, recentScans: [] },
  });
  assert.equal(snapshot.status, "error");
  assert.match(snapshot.detail, /not found/i);
});