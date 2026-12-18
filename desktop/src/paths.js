import fs from "node:fs";
import path from "node:path";

export function projectRootFromSourceDir(sourceDir) {
  return path.resolve(sourceDir, "..", "..");
}

export function dashboardDirectory({ isPackaged, resourcesPath, projectRoot }) {
  if (isPackaged) return path.join(resourcesPath, "dashboard");
  return path.join(projectRoot, "frontend", "dist");
}

export function resolvePython({ platform, env, projectRoot, resourcesPath, isPackaged }) {
  const override = String(env.AGENTSHIELD_PYTHON || "").trim();
  if (override) {
    if (!fs.existsSync(override)) {
      throw new Error("AGENTSHIELD_PYTHON does not point at a Python executable.");
    }
    return override;
  }
  if (isPackaged) {
    return platform === "win32"
      ? path.join(resourcesPath, "python", "python.exe")
      : path.join(resourcesPath, "python", "bin", "python3");
  }
  const venv =
    platform === "win32"
      ? path.join(projectRoot, ".venv", "Scripts", "python.exe")
      : path.join(projectRoot, ".venv", "bin", "python");
  if (fs.existsSync(venv)) return venv;
  return platform === "win32" ? "python" : "python3";
}

export function envFileCandidates({ isPackaged, userData, execPath, projectRoot }) {
  const files = [];
  if (isPackaged) files.push(path.join(path.dirname(execPath), ".env"));
  files.push(path.join(userData, ".env"));
  if (!isPackaged) files.push(path.join(projectRoot, ".env"));
  return files;
}
