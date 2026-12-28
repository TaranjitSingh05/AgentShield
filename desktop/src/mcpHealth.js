import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

export const MCP_READY_DETAIL =
  "Ready: started automatically by your AI tool when it connects.";

export const healthProbeArgs = ["-m", "mcp_server.health_probe"];

export function pythonPathList(env, projectRoot) {
  const previous = String(env.PYTHONPATH || "");
  const parts = previous.split(path.delimiter).filter(Boolean);
  const resolvedRoot = path.resolve(projectRoot);
  if (!parts.includes(resolvedRoot)) parts.unshift(resolvedRoot);
  return parts.join(path.delimiter);
}

export function buildMcpChildEnv({ env, projectRoot, isolatedRuntime = false }) {
  const childEnv = {
    ...env,
    PYTHONPATH: pythonPathList(env, projectRoot),
    PYTHONUNBUFFERED: "1",
  };
  if (isolatedRuntime) childEnv.PYTHONNOUSERSITE = "1";
  return childEnv;
}

export function validateApprovedDirs(approvedDirs) {
  const valid = [];
  const issues = [];
  for (const entry of approvedDirs || []) {
    const dir = String(entry || "").trim();
    if (!dir) continue;
    try {
      const stats = fs.statSync(dir);
      if (!stats.isDirectory()) {
        issues.push(`Not a folder: ${dir}`);
        continue;
      }
      valid.push(path.resolve(dir));
    } catch {
      issues.push(`Folder not found: ${dir}`);
    }
  }
  return { valid, issues };
}

function spawnProbe({ pythonPath, projectRoot, env, isolatedRuntime, spawnImpl }) {
  return new Promise((resolve, reject) => {
    const childEnv = buildMcpChildEnv({ env, projectRoot, isolatedRuntime });
    let child;
    try {
      child = spawnImpl(path.resolve(pythonPath), healthProbeArgs, {
        cwd: path.resolve(projectRoot),
        env: childEnv,
        windowsHide: true,
        stdio: ["ignore", "pipe", "pipe"],
      });
    } catch (error) {
      reject(error);
      return;
    }
    const chunks = [];
    const errors = [];
    child.stdout.on("data", (chunk) => chunks.push(chunk));
    child.stderr.on("data", (chunk) => errors.push(chunk));
    child.once("error", reject);
    child.once("exit", (code) => {
      const text = Buffer.concat(chunks).toString("utf8").trim();
      let json = null;
      if (text) {
        try {
          json = JSON.parse(text);
        } catch {
          json = null;
        }
      }
      resolve({
        exitCode: code,
        json,
        stderrSnippet: Buffer.concat(errors).toString("utf8").slice(0, 500),
      });
    });
  });
}

export async function runMcpHealthProbe({
  pythonPath,
  projectRoot,
  env,
  isolatedRuntime = false,
  spawnImpl = spawn,
}) {
  const { exitCode, json, stderrSnippet } = await spawnProbe({
    pythonPath,
    projectRoot,
    env,
    isolatedRuntime,
    spawnImpl,
  });
  if (json && typeof json === "object") {
    return {
      ok: Boolean(json.ok),
      checks: json.checks || {},
      tools: json.tools || [],
      scanDecision: json.scan_decision || json.scanDecision || "",
      exitCode,
      error: json.error || "",
    };
  }
  return {
    ok: false,
    checks: {},
    tools: [],
    scanDecision: "",
    exitCode,
    error: stderrSnippet.trim() || `Health probe failed (exit ${exitCode ?? "?"}).`,
  };
}