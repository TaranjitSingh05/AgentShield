import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import test from "node:test";
import { launchMcp, mcpArgs } from "../src/mcpProcess.js";

test("mcp launch arguments stay fixed and shell-free", () => {
  assert.deepEqual(mcpArgs, ["-m", "mcp_server"]);
});

test("launchMcp resolves when the child stays alive", async () => {
  const child = new EventEmitter();
  child.stdout = new EventEmitter();
  child.stderr = new EventEmitter();
  child.exitCode = null;
  let seen;
  const handle = await launchMcp({
    pythonPath: "python",
    projectRoot: process.cwd(),
    env: {},
    settleMs: 50,
    spawnImpl(command, args, options) {
      seen = { command, args, options };
      return child;
    },
  });
  assert.equal(handle, child);
  assert.equal(seen.command, "python");
  assert.deepEqual(seen.args, ["-m", "mcp_server"]);
  assert.equal(seen.options.shell, undefined);
});