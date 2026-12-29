import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import test from "node:test";
import { attachBackendLogs, backendArgs, launchBackend, pickPort, stopBackend, waitForHealth } from "../src/backendProcess.js";

test("backend launch arguments stay fixed and shell-free", () => {
  assert.deepEqual(backendArgs, ["-m", "backend"]);
});

test("waitForHealth resolves on HTTP 200 and rejects after the process exits", async () => {
  const server = http.createServer((_req, res) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end('{"status":"ok"}');
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const port = server.address().port;
  const child = new EventEmitter();
  child.exitCode = null;
  try {
    await waitForHealth(`http://127.0.0.1:${port}/health`, { child, timeoutMs: 2000 });
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
  const exited = new EventEmitter();
  exited.exitCode = 1;
  await assert.rejects(
    waitForHealth("http://127.0.0.1:9/health", { child: exited, timeoutMs: 200 }),
    /exited/,
  );
});

test("launchBackend starts python -m backend and redacts logs", async () => {
  const server = http.createServer((_req, res) => {
    res.writeHead(200);
    res.end("ok");
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const apiPort = server.address().port;
  const logDir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-log-"));
  const logPath = path.join(logDir, "backend.log");
  const secret = "desktop-test-key-value";
  const child = new EventEmitter();
  child.exitCode = null;
  child.stdout = new EventEmitter();
  child.stderr = new EventEmitter();
  let seen;
  try {
    const handle = await launchBackend({
      pythonPath: "python",
      projectRoot: logDir,
      apiPort,
      instanceDir: path.join(logDir, "instance"),
      logPath,
      secrets: [secret],
      env: { AGENTSHIELD_API_KEY: secret, PYTHONPATH: "" },
      timeoutMs: 2000,
      spawnImpl(command, args, options) {
        seen = { command, args, options };
        return child;
      },
    });
    assert.equal(handle, child);
    assert.equal(seen.command, "python");
    assert.deepEqual(seen.args, ["-m", "backend"]);
    assert.equal(seen.options.shell, undefined);
    assert.equal(seen.options.windowsHide, true);
    assert.equal(seen.options.cwd, logDir);
    assert.equal(seen.options.env.AGENTSHIELD_PORT, String(apiPort));
    assert.equal(seen.options.env.AGENTSHIELD_INSTANCE_DIR, path.join(logDir, "instance"));
    assert.equal(seen.options.env.PYTHONUNBUFFERED, "1");
    assert.equal(seen.options.env.PYTHONPATH.split(path.delimiter)[0], logDir);
    child.stdout.emit("data", Buffer.from(`AGENTSHIELD_API_KEY=${secret}\n`));
    await new Promise((resolve) => setTimeout(resolve, 50));
    const text = fs.readFileSync(logPath, "utf8");
    assert.equal(text.includes(secret), false);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test("attachBackendLogs and stopBackend control the child process", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-stop-"));
  const logPath = path.join(dir, "backend.log");
  const child = new EventEmitter();
  child.stdout = new EventEmitter();
  child.stderr = new EventEmitter();
  child.exitCode = null;
  const stream = attachBackendLogs(child, { logPath, secrets: ["desktop-test-key-value"] });
  child.stdout.emit("data", Buffer.from("ready\n"));
  await new Promise((resolve) => stream.end(resolve));
  assert.match(fs.readFileSync(logPath, "utf8"), /ready/);

  const sleeper = spawn(process.execPath, ["-e", "setTimeout(() => {}, 60000)"], {
    windowsHide: true,
    stdio: "ignore",
  });
  await Promise.race([
    new Promise((resolve) => sleeper.once("exit", resolve)),
    stopBackend(sleeper),
  ]);
  assert.notEqual(sleeper.exitCode, null);
});

test("pickPort returns a local port", async () => {
  const port = await pickPort();
  assert.equal(Number.isInteger(port), true);
  assert.ok(port > 0);
});
