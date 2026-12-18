import { app, BrowserWindow, dialog } from "electron";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { launchBackend, stopBackend, pickPort } from "./backendProcess.js";
import { createDashboardServer } from "./dashboardServer.js";
import { applyEnvFile, redactLine } from "./envFile.js";
import {
  dashboardDirectory,
  envFileCandidates,
  projectRootFromSourceDir,
  resolvePython,
} from "./paths.js";
import { browserWindowOptions } from "./windowOptions.js";

const sourceDir = path.dirname(fileURLToPath(import.meta.url));

app.setName("AgentShield");
if (process.platform === "win32") {
  app.setAppUserModelId("com.agentshield.desktop");
}

let backend = null;
let dashboard = null;
let mainWindow = null;
let shuttingDown = false;

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  });
  app.on("web-contents-created", (_event, contents) => {
    contents.on("will-attach-webview", (event) => event.preventDefault());
    contents.setWindowOpenHandler(() => ({ action: "deny" }));
  });
  app.on("window-all-closed", () => {
    if (!shuttingDown) app.quit();
  });
  app.on("before-quit", (event) => {
    if (shuttingDown) return;
    event.preventDefault();
    shuttingDown = true;
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.destroy();
    shutdown().finally(() => app.quit());
  });
  app.whenReady().then(start).catch((error) => {
    reportStartupFailure(error);
  });
}

async function start() {
  const userData = app.getPath("userData");
  const isPackaged = app.isPackaged;
  const projectRoot = isPackaged
    ? path.join(process.resourcesPath, "agentshield")
    : projectRootFromSourceDir(sourceDir);
  for (const file of envFileCandidates({
    isPackaged,
    userData,
    execPath: process.execPath,
    projectRoot,
  })) {
    applyEnvFile(file, process.env);
  }
  const apiKey = String(process.env.AGENTSHIELD_API_KEY || "").trim();
  if (!apiKey) {
    throw new Error(
      "AGENTSHIELD_API_KEY is not set. Add it to the environment or to a .env file, then start the app again.",
    );
  }
  const dashDir = dashboardDirectory({
    isPackaged,
    resourcesPath: process.resourcesPath,
    projectRoot,
  });
  if (!fs.existsSync(path.join(dashDir, "index.html"))) {
    throw new Error(
      isPackaged
        ? "The packaged dashboard files are missing."
        : "The dashboard build is missing. From the desktop folder, run npm run dev.",
    );
  }
  const pythonPath = resolvePython({
    platform: process.platform,
    env: process.env,
    projectRoot,
    resourcesPath: process.resourcesPath,
    isPackaged,
  });
  if (pythonPath.includes(path.sep) && !fs.existsSync(pythonPath)) {
    throw new Error(
      isPackaged
        ? "The packaged Python runtime is missing. From the desktop folder, run npm run pack:win."
        : `Python was not found at ${pythonPath}. Create the project .venv or set AGENTSHIELD_PYTHON.`,
    );
  }
  const apiPort = await pickPort();
  const instanceDir = path.join(userData, "instance");
  const logPath = path.join(userData, "logs", "backend.log");
  const secrets = [process.env.AGENTSHIELD_API_KEY, process.env.AGENTSHIELD_MODEL_API_KEY];
  backend = await launchBackend({
    pythonPath,
    projectRoot,
    apiPort,
    instanceDir,
    logPath,
    secrets,
    env: process.env,
    isolatedRuntime: isPackaged,
  });
  dashboard = createDashboardServer({ dashboardDir: dashDir, apiPort, apiKey });
  const address = await dashboard.listen();
  const preloadPath = path.join(sourceDir, "preload.cjs");
  mainWindow = new BrowserWindow(browserWindowOptions(preloadPath));
  const origin = new URL(address.url).origin;
  lockNavigation(mainWindow.webContents, origin);
  mainWindow.once("ready-to-show", () => {
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.show();
  });
  await mainWindow.loadURL(address.url);
}

function lockNavigation(contents, origin) {
  const allow = (event, url) => {
    if (!sameOrigin(url, origin)) event.preventDefault();
  };
  contents.setWindowOpenHandler(() => ({ action: "deny" }));
  contents.on("will-navigate", allow);
  contents.on("will-redirect", allow);
}

function sameOrigin(url, origin) {
  try {
    return new URL(url).origin === origin;
  } catch {
    return false;
  }
}

async function shutdown() {
  const child = backend;
  backend = null;
  if (dashboard) {
    const current = dashboard;
    dashboard = null;
    await current.close().catch(() => {});
  }
  if (child) await stopBackend(child);
}

function reportStartupFailure(error) {
  shuttingDown = true;
  const raw = error instanceof Error ? error.message : "The desktop shell could not start.";
  const safe = redactLine(raw, [process.env.AGENTSHIELD_API_KEY, process.env.AGENTSHIELD_MODEL_API_KEY]);
  const logPath = path.join(app.getPath("userData"), "logs", "backend.log");
  const text = [
    "The local API did not start, so the dashboard was not opened.",
    "Documents were not sent on for scanning.",
    "",
    safe.slice(0, 500),
    "",
    `Backend log: ${logPath}`,
  ].join("\n");
  try {
    dialog.showErrorBox("AgentShield", text);
  } catch {
    // The process is exiting either way.
  }
  shutdown().finally(() => app.exit(1));
}

process.on("exit", () => {
  if (!backend || !backend.pid || backend.exitCode !== null) return;
  if (process.platform === "win32") {
    spawnSync("taskkill", ["/PID", String(backend.pid), "/T", "/F"], {
      windowsHide: true,
      stdio: "ignore",
    });
    return;
  }
  try {
    backend.kill("SIGTERM");
  } catch {
    // already gone
  }
});
