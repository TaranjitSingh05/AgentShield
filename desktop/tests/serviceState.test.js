import assert from "node:assert/strict";
import test from "node:test";
import { initialServiceStatus, markReady, markChecking } from "../src/serviceState.js";

test("mcp ready status keeps activity fields", () => {
  const base = initialServiceStatus();
  const next = markReady("mcp", base, "ready detail", {
    lastConnectedAt: "2026-01-01T00:00:00Z",
    recentScans: [{ timestamp: "t", tool: "scan_text", fileName: "-", decision: "allow" }],
    checks: { probe: true },
  });
  assert.equal(next.mcp.status, "ready");
  assert.equal(next.mcp.lastConnectedAt, "2026-01-01T00:00:00Z");
  assert.equal(next.mcp.recentScans.length, 1);
  assert.equal(next.mcp.checks.probe, true);
});

test("markChecking updates mcp without dropping fields", () => {
  const base = markReady("mcp", initialServiceStatus(), "x", { lastConnectedAt: "t" });
  const checking = markChecking("mcp", base, "Checking…");
  assert.equal(checking.mcp.status, "checking");
  assert.equal(checking.mcp.lastConnectedAt, "t");
});