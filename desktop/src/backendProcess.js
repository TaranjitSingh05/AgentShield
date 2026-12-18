import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import path from "node:path";
import { redactLine } from "./envFile.js";

export const backendArgs = ["-m", "backend"];

export function pickPort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      const port = typeof address === "object" && address ? address.port : 0;
      server.close(() => {
        if (!port) reject(new Error("Could not reserve a local port."));
        else resolve(port);
      });
    });
  });
}

export function waitForHealth(url, { child, timeoutMs, intervalMs = 300 }) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    let timer = null;
    let settled = false;
    const finish = (error) => {
      if (settled) return;
      settled = true;
      if (timer) clearTimeout(timer);
      child.off("exit", onExit);
      if (error) reject(error);
      else resolve();
    };
    const onExit = () => finish(new Error("The API process exited before /health responded."));
    if (child.exitCode !== null && child.exitCode !== undefined) {
      onExit();
      return;
    }
    child.once("exit", onExit);
    const attempt = () => {
      if (settled) return;
      if (Date.now() - started > timeoutMs) {
        finish(new Error("The API did not respond on /health before the deadline."));
        return;
      }
      const req = http.get(url, (res) => {
        res.resume();
        if (res.statusCode === 200) finish();
        else timer = setTimeout(attempt, intervalMs);
      });
      req.setTimeout(2000, () => req.destroy());
      req.on("error", () => {
        if (!settled) timer = setTimeout(attempt, intervalMs);
      });
    };
    attempt();
  });
}

export function attachBackendLogs(child, { logPath, secrets }) {
  fs.mkdirSync(path.dirname(logPath), { recursive: true });
  const stream = fs.createWriteStream(logPath, { flags: "a" });
  stream.on("error", () => {});
  const onData = (chunk) => {
    stream.write(redactLine(chunk.toString("utf8"), secrets));
  };
  child.stdout?.on("data", onData);
  child.stderr?.on("data", onData);
  child.once("exit", () => stream.end());
  return stream;
}

function pythonPathList(env, projectRoot) {
  const previous = String(env.PYTHONPATH || "");
  const parts = previous.split(path.delimiter).filter(Boolean);
  if (!parts.includes(projectRoot)) parts.unshift(projectRoot);
  return parts.join(path.delimiter);
}

export function launchBackend({
  pythonPath,
  projectRoot,
  apiPort,
  instanceDir,
  logPath,
  secrets,
  env,
  isolatedRuntime = false,
  timeoutMs = 180000,
  spawnImpl = spawn,
}) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const fail = (error) => {
      if (settled) return;
      settled = true;
      Promise.resolve(stopBackend(child)).finally(() => reject(error));
    };
    const succeed = (value) => {
      if (settled) return;
      settled = true;
      resolve(value);
    };
    const childEnv = {
      ...env,
      PYTHONPATH: pythonPathList(env, projectRoot),
      PYTHONUNBUFFERED: "1",
      AGENTSHIELD_PORT: String(apiPort),
      AGENTSHIELD_INSTANCE_DIR: instanceDir,
    };
    if (isolatedRuntime) childEnv.PYTHONNOUSERSITE = "1";
    let child;
    try {
      child = spawnImpl(pythonPath, backendArgs, {
        cwd: projectRoot,
        env: childEnv,
        windowsHide: true,
        stdio: ["ignore", "pipe", "pipe"],
      });
    } catch (error) {
      reject(error);
      return;
    }
    if (logPath) attachBackendLogs(child, { logPath, secrets });
    child.once("error", (error) => fail(error));
    const healthUrl = `http://127.0.0.1:${apiPort}/health`;
    waitForHealth(healthUrl, { child, timeoutMs })
      .then(() => succeed(child))
      .catch((error) => fail(error));
  });
}

function canKill(child) {
  return Boolean(child) && Number.isInteger(child.pid) && child.pid > 0;
}

function taskkill(pid) {
  spawn("taskkill", ["/PID", String(pid), "/T", "/F"], { windowsHide: true, stdio: "ignore" });
}

export function stopBackend(child) {
  if (!child || (child.exitCode !== null && child.exitCode !== undefined)) {
    return Promise.resolve();
  }
  if (!canKill(child)) {
    try {
      child.kill?.();
    } catch {
      // The process handle is already gone.
    }
    return Promise.resolve();
  }
  return new Promise((resolve) => {
    let settled = false;
    const done = () => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve();
    };
    child.once("exit", done);
    const timer = setTimeout(() => {
      if (process.platform === "win32") taskkill(child.pid);
      else {
        try {
          child.kill("SIGKILL");
        } catch {
          // already gone
        }
      }
      setTimeout(done, 1000);
    }, 2000);
    if (process.platform === "win32") taskkill(child.pid);
    else {
      try {
        child.kill("SIGTERM");
      } catch {
        done();
      }
    }
    if (child.exitCode !== null && child.exitCode !== undefined) done();
  });
}
