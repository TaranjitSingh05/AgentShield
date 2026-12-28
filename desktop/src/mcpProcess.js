import { spawn } from "node:child_process";
import path from "node:path";
import { attachBackendLogs, stopBackend } from "./backendProcess.js";

export const mcpArgs = ["-m", "mcp_server"];

function pythonPathList(env, projectRoot) {
  const previous = String(env.PYTHONPATH || "");
  const parts = previous.split(path.delimiter).filter(Boolean);
  if (!parts.includes(projectRoot)) parts.unshift(projectRoot);
  return parts.join(path.delimiter);
}

export function launchMcp({
  pythonPath,
  projectRoot,
  logPath,
  secrets,
  env,
  isolatedRuntime = false,
  settleMs = 400,
  spawnImpl = spawn,
}) {
  return new Promise((resolve, reject) => {
    let settled = false;
    let child;
    const fail = (error) => {
      if (settled) return;
      settled = true;
      const handle = child;
      Promise.resolve(stopBackend(handle)).finally(() => reject(error));
    };
    const succeed = () => {
      if (settled) return;
      settled = true;
      resolve(child);
    };
    const childEnv = {
      ...env,
      PYTHONPATH: pythonPathList(env, projectRoot),
      PYTHONUNBUFFERED: "1",
    };
    if (isolatedRuntime) childEnv.PYTHONNOUSERSITE = "1";
    try {
      child = spawnImpl(pythonPath, mcpArgs, {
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
    child.once("exit", (code) => {
      if (!settled) fail(new Error(`The MCP guard exited early (${code ?? "unknown"}).`));
    });
    setTimeout(() => {
      if (child.exitCode !== null && child.exitCode !== undefined) {
        fail(new Error("The MCP guard exited before it could start."));
        return;
      }
      succeed();
    }, settleMs);
  });
}

export function stopMcp(child) {
  return stopBackend(child);
}