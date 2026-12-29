import { app, BrowserWindow, dialog, Notification } from "electron";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { ensureApiKey } from "./apiKeyStore.js";
import { ensureControlSecret } from "./controlIntegrity.js";
import { chooseStartRoute, shouldResetSetup } from "./cli.js";
import { launchBackend, stopBackend, pickPort } from "./backendProcess.js";
import { createDashboardServer } from "./dashboardServer.js";
import { applyEnvFile, redactLine } from "./envFile.js";
import { startEventNotifications } from "./eventNotifier.js";
import { trayStatusFromRuntime } from "./desktopStatus.js";
import { readProtectionPauseFile } from "./protectionPause.js";
import { createTrayManager } from "./trayManager.js";
import { registerDesktopIpc } from "./ipc.js";
import { checkingMcpStatus, evaluateMcpStatus } from "./mcpStatus.js";
import {
  dashboardDirectory,
  envFileCandidates,
  projectRootFromSourceDir,
  resolvePython,
} from "./paths.js";
import { buildGuardEnv } from "./runtimeEnv.js";
import { resolveSamplePaths } from "./samplePaths.js";
import {
  initialServiceStatus,
  markError,
  markRunning,
  markStopped,
} from "./serviceState.js";
import { loadUserConfig, resetUserSetup } from "./userConfig.js";
import { browserWindowOptions } from "./windowOptions.js";

const sourceDir = path.dirname(fileURLToPath(import.meta.url));
const desktopRoot = path.resolve(sourceDir, "..");

app.setName("AgentShield");
if (process.platform === "win32") {
  app.setAppUserModelId("com.agentshield.desktop");
}

let backend = null;
let dashboard = null;
let mcpStatusRefresh = null;
let mainWindow = null;
let shuttingDown = false;
let serviceStatus = initialServiceStatus();
let runtime = null;
let stopEventNotifications = null;
let trayManager = null;
let pauseWatcher = null;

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
  if (!String(process.env.AGENTSHIELD_API_KEY || "").trim()) {
    process.env.AGENTSHIELD_API_KEY = ensureApiKey(userData);
  }
  ensureControlSecret(userData);
  const apiKey = String(process.env.AGENTSHIELD_API_KEY || "").trim();
  if (shouldResetSetup()) {
    resetUserSetup(userData, { keepApprovedDirs: true });
  }
  const userConfig = loadUserConfig(userData);
  if (userConfig.launchAtLogin && (app.isPackaged || process.platform === "win32")) {
    app.setLoginItemSettings({ openAtLogin: true, path: process.execPath, args: [] });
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
  const samplePaths = resolveSamplePaths({ projectRoot, desktopRoot });

  runtime = {
    userData,
    projectRoot,
    pythonPath,
    apiPort,
    isPackaged,
    secrets,
    instanceDir,
    logPath,
    samplePaths,
    getUserConfig: () => loadUserConfig(userData),
    guardEnv: () =>
      buildGuardEnv({
        userConfig: loadUserConfig(userData),
        userData,
        projectRoot,
      }),
    apiKey: () => String(process.env.AGENTSHIELD_API_KEY || "").trim(),
  };

  await startBackend();
  await refreshMcpStatus(loadUserConfig(userData));

  dashboard = createDashboardServer({ dashboardDir: dashDir, apiPort, apiKey });
  const address = await dashboard.listen();
  const preloadPath = path.join(sourceDir, "preload.cjs");
  mainWindow = new BrowserWindow(browserWindowOptions(preloadPath));
  const origin = new URL(address.url).origin;
  lockNavigation(mainWindow.webContents, origin);
  function refreshDesktopChrome() {
    const status = trayStatusFromRuntime({ userData, serviceStatus });
    trayManager?.update(status);
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send("agentshield:protection-changed", readProtectionPauseFile(userData));
    }
  }

  trayManager = createTrayManager({
    onOpenDashboard: () => {
      if (!mainWindow || mainWindow.isDestroyed()) return;
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
    },
    onQuit: () => app.quit(),
    getStatus: () => trayStatusFromRuntime({ userData, serviceStatus }),
  });
  refreshDesktopChrome();

  if (pauseWatcher) clearInterval(pauseWatcher);
  let lastPauseActive = readProtectionPauseFile(userData).paused;
  pauseWatcher = setInterval(() => {
    const before = readProtectionPauseFile(userData);
    const after = readProtectionPauseFile(userData);
    if (before.paused && !after.paused) {
      notifyProtectionPauseChange("ended");
      refreshDesktopChrome();
    }
    if (!lastPauseActive && after.paused) {
      notifyProtectionPauseChange("started");
    }
    lastPauseActive = after.paused;
  }, 15_000);

  registerDesktopIpc({
    userData,
    mainWindow,
    onProtectionChanged: refreshDesktopChrome,
    onPauseNotify: (phase) => notifyProtectionPauseChange(phase),
    pythonPath,
    projectRoot,
    apiPort,
    samplePaths,
    guardEnv: runtime.guardEnv,
    isolatedRuntime: runtime.isPackaged,
    apiKey: runtime.apiKey,
    getServiceStatus: () => serviceStatus,
    refreshMcpStatus: async (config) => {
      await refreshMcpStatus(config ?? loadUserConfig(userData));
    },
    restartGuardServices: async (config) => {
      await refreshMcpStatus(config);
    },
    probeMcpGuard: async () => {
      const config = loadUserConfig(userData);
      const guardEnv = buildGuardEnv({ userConfig: config, userData, projectRoot: runtime.projectRoot });
      const probe = await evaluateMcpStatus({
        userConfig: config,
        guardEnv,
        userData,
        pythonPath: runtime.pythonPath,
        projectRoot: runtime.projectRoot,
        isolatedRuntime: runtime.isPackaged,
      });
      serviceStatus = { ...serviceStatus, mcp: probe };
      return { ok: probe.status === "ready", mcp: probe };
    },
  });
  mainWindow.once("ready-to-show", () => {
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.show();
  });
  const startRoute = chooseStartRoute(userConfig);
  const dashBase = address.url.replace(/\/$/, "");
  await mainWindow.loadURL(`${dashBase}/${startRoute}`);
  if (stopEventNotifications) stopEventNotifications();
  stopEventNotifications = startEventNotifications({
    userData,
    mainWindow,
    dashboardOrigin: new URL(dashBase).origin,
    getNotificationSettings: () => loadUserConfig(userData).notifications,
    auditLogPath: path.join(userData, "logs", "mcp_audit.log"),
  });
  refreshDesktopChrome();
}

async function startBackend() {
  serviceStatus = markRunning("backend", serviceStatus);
  try {
    backend = await launchBackend({
      pythonPath: runtime.pythonPath,
      projectRoot: runtime.projectRoot,
      apiPort: runtime.apiPort,
      instanceDir: runtime.instanceDir,
      logPath: runtime.logPath,
      secrets: runtime.secrets,
      env: process.env,
      isolatedRuntime: runtime.isPackaged,
    });
    backend.on("exit", (code) => {
      if (shuttingDown) {
        serviceStatus = markStopped("backend", serviceStatus);
        return;
      }
      serviceStatus = markError("backend", serviceStatus, `The API stopped unexpectedly (code ${code ?? "?"}).`);
    });
  } catch (error) {
    serviceStatus = markError(
      "backend",
      serviceStatus,
      error instanceof Error ? error.message : "The API could not start.",
    );
    throw error;
  }
}

async function refreshMcpStatus(userConfig) {
  const previous = mcpStatusRefresh;
  if (previous) await previous.catch(() => {});
  const guardEnv = buildGuardEnv({
    userConfig,
    userData: runtime.userData,
    projectRoot: runtime.projectRoot,
  });
  serviceStatus = { ...serviceStatus, mcp: checkingMcpStatus() };
  const work = evaluateMcpStatus({
    userConfig,
    guardEnv,
    userData: runtime.userData,
    pythonPath: runtime.pythonPath,
    projectRoot: runtime.projectRoot,
    isolatedRuntime: runtime.isPackaged,
  });
  mcpStatusRefresh = work;
  try {
    const mcp = await work;
    serviceStatus = { ...serviceStatus, mcp };
  } catch (error) {
    serviceStatus = markError(
      "mcp",
      serviceStatus,
      error instanceof Error ? error.message : "The MCP guard could not be checked.",
    );
  } finally {
    if (mcpStatusRefresh === work) mcpStatusRefresh = null;
  }
}

function lockNavigation(contents, origin) {
  const allow = (event, url) => {
    if (!sameOrigin(url, origin)) event.preventDefault();
  };
  contents.setWindowOpenHandler(() => ({ action: "deny" }));
  contents.on("will-navigate", allow);
  contents.on("will-redirect", allow);
}

function notifyProtectionPauseChange(phase) {
  if (!Notification.isSupported()) return;
  if (phase === "started") {
    new Notification({
      title: "AgentShield protection paused",
      body: "Blocking is off until the timer ends. Scans and logs continue.",
    }).show();
    return;
  }
  new Notification({
    title: "AgentShield protection resumed",
    body: "Blocking, flagging, and quarantine enforcement are on again.",
  }).show();
}

function sameOrigin(url, origin) {
  try {
    return new URL(url).origin === origin;
  } catch {
    return false;
  }
}

async function shutdown() {
  if (stopEventNotifications) {
    stopEventNotifications();
    stopEventNotifications = null;
  }
  if (pauseWatcher) {
    clearInterval(pauseWatcher);
    pauseWatcher = null;
  }
  trayManager?.destroy();
  trayManager = null;
  serviceStatus = markStopped("backend", markStopped("mcp", serviceStatus));
  const apiChild = backend;
  backend = null;
  if (mcpStatusRefresh) await mcpStatusRefresh.catch(() => {});
  if (dashboard) {
    const current = dashboard;
    dashboard = null;
    await current.close().catch(() => {});
  }
  await stopBackend(apiChild);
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

function forceKillChild(child) {
  if (!child || !child.pid || child.exitCode !== null) return;
  if (process.platform === "win32") {
    spawnSync("taskkill", ["/PID", String(child.pid), "/T", "/F"], {
      windowsHide: true,
      stdio: "ignore",
    });
    return;
  }
  try {
    child.kill("SIGTERM");
  } catch {
    // already gone
  }
}

process.on("exit", () => {
  forceKillChild(backend);
});