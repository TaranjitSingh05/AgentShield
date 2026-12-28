import assert from "node:assert/strict";
import test from "node:test";
import { healthProbeArgs } from "../src/mcpProcess.js";

test("mcpProcess re-exports health probe args (stdio guard is host-spawned)", () => {
  assert.deepEqual(healthProbeArgs, ["-m", "mcp_server.health_probe"]);
});