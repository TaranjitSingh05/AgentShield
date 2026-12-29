import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { healthProbeArgs, validateApprovedDirs } from "../src/mcpHealth.js";
import { runMcpHealthProbe } from "../src/mcpHealth.js";

test("health probe uses module entrypoint", () => {
  assert.deepEqual(healthProbeArgs, ["-m", "mcp_server.health_probe"]);
});

test("validateApprovedDirs accepts only existing directories", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-valid-"));
  try {
    const result = validateApprovedDirs([dir]);
    assert.equal(result.valid.length, 1);
    assert.equal(result.issues.length, 0);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  const missing = validateApprovedDirs(["C:\\definitely-not-a-real-folder-agentshield"]);
  assert.equal(missing.valid.length, 0);
  assert.ok(missing.issues.length > 0);
});

test("runMcpHealthProbe parses JSON stdout from probe child", async () => {
  const child = new EventEmitter();
  child.stdout = new EventEmitter();
  child.stderr = new EventEmitter();
  child.exitCode = null;
  let spawnArgs;
  const promise = runMcpHealthProbe({
    pythonPath: "python",
    projectRoot: process.cwd(),
    env: {},
    settleMs: 10,
    spawnImpl(command, args, options) {
      spawnArgs = { command, args, options };
      process.nextTick(() => {
        child.emit("spawn");
        child.stdout.emit(
          "data",
          Buffer.from(
            JSON.stringify({
              ok: true,
              checks: { stdio_connect: true, tools_listed: true, self_test_scan: true },
              tools: ["scan_text"],
              scan_decision: "allow",
            }),
          ),
        );
        child.emit("exit", 0);
      });
      return child;
    },
  });
  const result = await promise;
  assert.equal(result.ok, true);
  assert.equal(result.scanDecision, "allow");
  assert.equal(spawnArgs.args[1], "mcp_server.health_probe");
  assert.equal(spawnArgs.options.shell, undefined);
});