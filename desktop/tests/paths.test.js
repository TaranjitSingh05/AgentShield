import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import {
  dashboardDirectory,
  envFileCandidates,
  projectRootFromSourceDir,
  resolvePython,
} from "../src/paths.js";

test("source directory maps to the repository root and the built dashboard", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-paths-"));
  const sourceDir = path.join(root, "desktop", "src");
  assert.equal(projectRootFromSourceDir(sourceDir), root);
  assert.equal(
    dashboardDirectory({ isPackaged: false, resourcesPath: path.join(root, "resources"), projectRoot: root }),
    path.join(root, "frontend", "dist"),
  );
  assert.equal(
    dashboardDirectory({ isPackaged: true, resourcesPath: path.join(root, "resources"), projectRoot: root }),
    path.join(root, "resources", "dashboard"),
  );
});

test("resolvePython prefers an override, then the packaged runtime, then the venv", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-python-"));
  const override = path.join(root, "custom-python.exe");
  fs.writeFileSync(override, "");
  assert.equal(
    resolvePython({
      platform: "win32",
      env: { AGENTSHIELD_PYTHON: override },
      projectRoot: root,
      resourcesPath: root,
      isPackaged: false,
    }),
    override,
  );
  assert.throws(
    () =>
      resolvePython({
        platform: "win32",
        env: { AGENTSHIELD_PYTHON: path.join(root, "missing.exe") },
        projectRoot: root,
        resourcesPath: root,
        isPackaged: false,
      }),
    /AGENTSHIELD_PYTHON/,
  );
  const resources = path.join(root, "resources");
  assert.equal(
    resolvePython({
      platform: "win32",
      env: {},
      projectRoot: root,
      resourcesPath: resources,
      isPackaged: true,
    }),
    path.join(resources, "python", "python.exe"),
  );
  const venv = path.join(root, ".venv", "Scripts", "python.exe");
  fs.mkdirSync(path.dirname(venv), { recursive: true });
  fs.writeFileSync(venv, "");
  assert.equal(
    resolvePython({
      platform: "win32",
      env: {},
      projectRoot: root,
      resourcesPath: resources,
      isPackaged: false,
    }),
    venv,
  );
});

test("env files prefer the process environment, then the exe, app data, and the repo", () => {
  const files = envFileCandidates({
    isPackaged: true,
    userData: path.join("C:", "Users", "me", "AppData", "Roaming", "AgentShield"),
    execPath: path.join("C:", "Program Files", "AgentShield", "AgentShield.exe"),
    projectRoot: path.join("C:", "src"),
  });
  assert.deepEqual(files, [
    path.join("C:", "Program Files", "AgentShield", ".env"),
    path.join("C:", "Users", "me", "AppData", "Roaming", "AgentShield", ".env"),
  ]);
  const devFiles = envFileCandidates({
    isPackaged: false,
    userData: path.join("C:", "AppData", "AgentShield"),
    execPath: path.join("C:", "electron.exe"),
    projectRoot: path.join("C:", "src"),
  });
  assert.deepEqual(devFiles, [
    path.join("C:", "AppData", "AgentShield", ".env"),
    path.join("C:", "src", ".env"),
  ]);
});
