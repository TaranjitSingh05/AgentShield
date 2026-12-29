import { app, ipcMain, dialog } from "electron";
import fs from "node:fs";
import path from "node:path";
import { backupConfigFile, writeConfigFile } from "./configWriter.js";
import { runSelfTest } from "./selfTest.js";
import {
  buildAgentshieldMcpServerEntry,
  buildToolConfigDocument,
  claudeDesktopConfigPath,
  cursorMcpConfigPath,
  mergeToolConfig,
} from "./toolConfigs.js";
import {
  assessClaudeCodeHooks,
  claudeCodeHooksInstalled,
  claudeCodeSettingsPath,
  mergeClaudeCodeHooks,
  removeClaudeCodeHooks,
} from "./claudeCodeHooks.js";
import { listPendingApprovals, resolveApproval } from "./approvals.js";
import { DEFAULT_ACTION_GUARD, mergeUserConfigActionGuard } from "./actionGuard.js";
import {
  pauseUntilForPreset,
  protectionPauseSummary,
  readProtectionPauseFile,
  writeProtectionPauseFile,
} from "./protectionPause.js";
import { mergeNotificationSettings } from "./notificationPolicy.js";
import { assessFolderForApproval } from "./approvedFolderPolicy.js";
import { loadUserConfig, resetUserSetup, saveUserConfig } from "./userConfig.js";
import {
  connectAiTool,
  disconnectAiTool,
  listAiToolCards,
  previewAiToolConnect,
  repairAiTool,
  testAiToolConnection,
} from "./aiTools.js";
import { withMcpClientId } from "./toolConfigs.js";

function claudeHookOptions(ctx) {
  const hookEnv = withMcpClientId(ctx.guardEnv(), "claude_code");
  return {
    pythonPath: ctx.pythonPath,
    projectRoot: ctx.projectRoot,
    hookEnv,
    guardEnv: hookEnv,
    platform: process.platform,
  };
}

function aiToolsContext(ctx) {
  return {
    userData: ctx.userData,
    pythonPath: ctx.pythonPath,
    projectRoot: ctx.projectRoot,
    userConfig: loadUserConfig(ctx.userData),
    isolatedRuntime: Boolean(ctx.isolatedRuntime),
    spawnImpl: ctx.spawnImpl,
  };
}

function readClaudeCodeSettingsText() {
  const configPath = claudeCodeSettingsPath();
  if (!fs.existsSync(configPath)) return { configPath, existing: "" };
  return { configPath, existing: fs.readFileSync(configPath, "utf8") };
}

export function registerDesktopIpc(ctx) {
  ipcMain.handle("agentshield:getSetupState", () => {
    const config = loadUserConfig(ctx.userData);
    const pause = readProtectionPauseFile(ctx.userData);
    return {
      setupComplete: config.setupComplete,
      approvedDirs: config.approvedDirs,
      mcpUrlFetchEnabled: Boolean(config.mcpUrlFetchEnabled),
      actionGuard: config.actionGuard,
      notifications: config.notifications,
      tourComplete: config.tourComplete,
      launchAtLogin: config.launchAtLogin,
      protectionPause: pause,
      protectionPauseSummary: protectionPauseSummary(pause),
    };
  });

  ipcMain.handle("agentshield:getProtectionPause", () => {
    const pause = readProtectionPauseFile(ctx.userData);
    return { ok: true, pause, summary: protectionPauseSummary(pause) };
  });

  ipcMain.handle("agentshield:setProtectionPause", (_event, payload) => {
    const preset = String(payload?.preset || "").trim();
    if (!preset || !["15m", "1h"].includes(preset)) {
      return { ok: false, error: "preset is required (15m or 1h)." };
    }
    const until = pauseUntilForPreset(preset);
    if (until == null) return { ok: false, error: "invalid pause preset" };
    try {
      writeProtectionPauseFile(ctx.userData, {
        paused: true,
        until,
        note: preset,
        auditLogPath: path.join(ctx.userData, "logs", "mcp_audit.log"),
      });
    } catch (error) {
      return { ok: false, error: error instanceof Error ? error.message : "could not pause" };
    }
    ctx.onProtectionChanged?.();
    ctx.onPauseNotify?.("started");
    const pause = readProtectionPauseFile(ctx.userData);
    return { ok: true, pause, summary: protectionPauseSummary(pause) };
  });

  ipcMain.handle("agentshield:resumeProtection", () => {
    writeProtectionPauseFile(ctx.userData, {
      paused: false,
      until: null,
      auditLogPath: path.join(ctx.userData, "logs", "mcp_audit.log"),
    });
    ctx.onPauseNotify?.("ended");
    ctx.onProtectionChanged?.();
    const pause = readProtectionPauseFile(ctx.userData);
    return { ok: true, pause, summary: protectionPauseSummary(pause) };
  });

  ipcMain.handle("agentshield:saveNotificationSettings", async (_event, settings) => {
    const current = loadUserConfig(ctx.userData);
    const saved = saveUserConfig(ctx.userData, {
      ...current,
      notifications: mergeNotificationSettings(settings),
    });
    return { ok: true, notifications: saved.notifications };
  });

  ipcMain.handle("agentshield:setTourComplete", (_event, { complete }) => {
    const current = loadUserConfig(ctx.userData);
    const saved = saveUserConfig(ctx.userData, { ...current, tourComplete: Boolean(complete) });
    return { ok: true, tourComplete: saved.tourComplete };
  });

  ipcMain.handle("agentshield:setLaunchAtLogin", (_event, { enabled }) => {
    const current = loadUserConfig(ctx.userData);
    const launchAtLogin = Boolean(enabled);
    const saved = saveUserConfig(ctx.userData, { ...current, launchAtLogin });
    if (app.isPackaged || process.platform === "win32") {
      app.setLoginItemSettings({
        openAtLogin: launchAtLogin,
        path: process.execPath,
        args: [],
      });
    }
    return { ok: true, launchAtLogin: saved.launchAtLogin };
  });

  ipcMain.handle("agentshield:saveMcpUrlFetch", async (_event, { enabled }) => {
    const current = loadUserConfig(ctx.userData);
    const saved = saveUserConfig(ctx.userData, {
      ...current,
      mcpUrlFetchEnabled: Boolean(enabled),
    });
    await ctx.refreshMcpStatus(saved);
    return { ok: true, mcpUrlFetchEnabled: saved.mcpUrlFetchEnabled };
  });

  ipcMain.handle("agentshield:pickApprovedFolder", async () => {
    const result = await dialog.showOpenDialog(ctx.mainWindow, {
      title: "Choose an approved folder",
      properties: ["openDirectory", "dontAddToRecent"],
    });
    if (result.canceled || !result.filePaths?.length) return { canceled: true, path: "" };
    const picked = path.resolve(result.filePaths[0]);
    const assessment = assessFolderForApproval(picked);
    if (!assessment.ok) {
      return { canceled: true, path: "", error: assessment.message };
    }
    return { canceled: false, path: picked };
  });

  ipcMain.handle("agentshield:pickWatchedFolder", async () => {
    const result = await dialog.showOpenDialog(ctx.mainWindow, {
      title: "Choose a folder to watch",
      properties: ["openDirectory", "dontAddToRecent"],
    });
    if (result.canceled || !result.filePaths?.length) return { canceled: true, path: "" };
    return { canceled: false, path: path.resolve(result.filePaths[0]) };
  });

  ipcMain.handle("agentshield:resetSetup", async (_event, payload) => {
    const keepApprovedDirs = payload?.keepApprovedDirs !== false;
    const saved = resetUserSetup(ctx.userData, { keepApprovedDirs });
    await ctx.refreshMcpStatus(saved);
    return {
      ok: true,
      setupComplete: saved.setupComplete,
      approvedDirs: saved.approvedDirs,
    };
  });

  ipcMain.handle("agentshield:completeSetup", async (_event, payload) => {
    const dirs = Array.isArray(payload?.approvedDirs)
      ? payload.approvedDirs.map((entry) => path.resolve(String(entry)))
      : [];
    if (dirs.length === 0) {
      return { ok: false, error: "Choose at least one folder your assistant may read." };
    }
    for (const dir of dirs) {
      const assessment = assessFolderForApproval(dir);
      if (!assessment.ok) {
        return { ok: false, error: assessment.message };
      }
    }
    const saved = saveUserConfig(ctx.userData, { setupComplete: true, approvedDirs: dirs });
    await ctx.restartGuardServices(saved);
    return { ok: true, approvedDirs: saved.approvedDirs };
  });

  ipcMain.handle("agentshield:getServiceStatus", () => ({ ...ctx.getServiceStatus() }));

  ipcMain.handle("agentshield:refreshMcpStatus", async () => {
    await ctx.refreshMcpStatus();
    return { ...ctx.getServiceStatus() };
  });

  ipcMain.handle("agentshield:probeMcpGuard", () => ctx.probeMcpGuard());

  ipcMain.handle("agentshield:previewToolConfig", (_event, { target }) => {
    const clientId = target === "claude" ? "claude_desktop" : "cursor";
    const serverEntry = buildAgentshieldMcpServerEntry({
      pythonPath: ctx.pythonPath,
      projectRoot: ctx.projectRoot,
      guardEnv: withMcpClientId(ctx.guardEnv(), clientId),
    });
    const configPath =
      target === "claude" ? claudeDesktopConfigPath(process.env.APPDATA) : cursorMcpConfigPath();
    let existing = "";
    if (fs.existsSync(configPath)) existing = fs.readFileSync(configPath, "utf8");
    const text = existing.trim() ? mergeToolConfig(existing, serverEntry) : JSON.stringify(buildToolConfigDocument(serverEntry), null, 2) + "\n";
    return {
      target,
      configPath,
      exists: Boolean(existing.trim()),
      text,
    };
  });

  ipcMain.handle("agentshield:applyToolConfig", (_event, { target, confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing a host config file." };
    }
    const clientId = target === "claude" ? "claude_desktop" : "cursor";
    const serverEntry = buildAgentshieldMcpServerEntry({
      pythonPath: ctx.pythonPath,
      projectRoot: ctx.projectRoot,
      guardEnv: withMcpClientId(ctx.guardEnv(), clientId),
    });
    const configPath =
      target === "claude" ? claudeDesktopConfigPath(process.env.APPDATA) : cursorMcpConfigPath();
    const hadFile = fs.existsSync(configPath);
    let existing = "";
    if (hadFile) existing = fs.readFileSync(configPath, "utf8");
    const next = existing.trim()
      ? mergeToolConfig(existing, serverEntry)
      : JSON.stringify(buildToolConfigDocument(serverEntry), null, 2) + "\n";
    const backup = backupConfigFile(configPath);
    writeConfigFile(configPath, next);
    return { ok: true, configPath, backupPath: backup };
  });

  ipcMain.handle("agentshield:listPendingApprovals", () => {
    return { ok: true, pending: listPendingApprovals(ctx.userData) };
  });

  ipcMain.handle("agentshield:resolveApproval", (_event, payload) => {
    const id = String(payload?.id || "").trim();
    const mode = String(payload?.mode || "").trim().toLowerCase();
    if (!id) return { ok: false, error: "Missing approval id." };
    let decision = "denied";
    let alwaysDeny = false;
    if (mode === "approve" || mode === "approve_once") {
      decision = "approved";
    } else if (mode === "always_deny") {
      decision = "denied";
      alwaysDeny = true;
    } else if (mode === "deny") {
      decision = "denied";
    } else {
      return { ok: false, error: "mode must be approve_once, deny, or always_deny" };
    }
    const resolved = resolveApproval(ctx.userData, id, { decision, alwaysDeny });
    return resolved ? { ok: true } : { ok: false, error: "Approval request not found." };
  });

  ipcMain.handle("agentshield:saveActionGuard", async (_event, { actionGuard }) => {
    const current = loadUserConfig(ctx.userData);
    const nextPolicy = mergeUserConfigActionGuard({ actionGuard });
    const saved = saveUserConfig(ctx.userData, { ...current, actionGuard: nextPolicy });
    await ctx.refreshMcpStatus(saved);
    return { ok: true, actionGuard: saved.actionGuard };
  });

  ipcMain.handle("agentshield:getActionGuardDefaults", () => ({
    ok: true,
    defaults: DEFAULT_ACTION_GUARD,
  }));

  ipcMain.handle("agentshield:getClaudeCodeHookStatus", () => {
    const { configPath, existing } = readClaudeCodeSettingsText();
    const status = assessClaudeCodeHooks(existing, claudeHookOptions(ctx));
    return {
      configPath,
      exists: Boolean(existing.trim()),
      ...status,
    };
  });

  ipcMain.handle("agentshield:previewClaudeCodeHooks", () => {
    const { configPath, existing } = readClaudeCodeSettingsText();
    const text = mergeClaudeCodeHooks(existing, claudeHookOptions(ctx));
    const status = assessClaudeCodeHooks(existing, claudeHookOptions(ctx));
    return {
      configPath,
      exists: Boolean(existing.trim()),
      installed: claudeCodeHooksInstalled(existing),
      healthy: status.ok,
      issue: status.issue || "",
      text,
    };
  });

  ipcMain.handle("agentshield:applyClaudeCodeHooks", (_event, { confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing Claude Code settings." };
    }
    const configPath = claudeCodeSettingsPath();
    const hadFile = fs.existsSync(configPath);
    let existing = "";
    if (hadFile) existing = fs.readFileSync(configPath, "utf8");
    const next = mergeClaudeCodeHooks(existing, claudeHookOptions(ctx));
    const backup = backupConfigFile(configPath);
    writeConfigFile(configPath, next);
    return { ok: true, configPath, backupPath: backup };
  });

  ipcMain.handle("agentshield:repairClaudeCodeHooks", (_event, { confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing Claude Code settings." };
    }
    const configPath = claudeCodeSettingsPath();
    const hadFile = fs.existsSync(configPath);
    let existing = "";
    if (hadFile) existing = fs.readFileSync(configPath, "utf8");
    const next = mergeClaudeCodeHooks(existing, claudeHookOptions(ctx));
    const backup = backupConfigFile(configPath);
    writeConfigFile(configPath, next);
    const status = assessClaudeCodeHooks(next, claudeHookOptions(ctx));
    return {
      ok: status.ok,
      configPath,
      backupPath: backup,
      healthy: status.ok,
      issue: status.issue || "",
    };
  });

  ipcMain.handle("agentshield:removeClaudeCodeHooks", (_event, { confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing Claude Code settings." };
    }
    const configPath = claudeCodeSettingsPath();
    if (!fs.existsSync(configPath)) {
      return { ok: true, configPath, backupPath: null, removed: false };
    }
    const existing = fs.readFileSync(configPath, "utf8");
    if (!claudeCodeHooksInstalled(existing)) {
      return { ok: true, configPath, backupPath: null, removed: false };
    }
    const next = removeClaudeCodeHooks(existing);
    const backup = backupConfigFile(configPath);
    writeConfigFile(configPath, next);
    return { ok: true, configPath, backupPath: backup, removed: true };
  });

  ipcMain.handle("agentshield:listAiTools", () => {
    return {
      ok: true,
      tools: listAiToolCards(aiToolsContext(ctx), claudeHookOptions(ctx)),
    };
  });

  ipcMain.handle("agentshield:previewAiToolConnect", (_event, { toolId }) => {
    return previewAiToolConnect(String(toolId || ""), aiToolsContext(ctx), claudeHookOptions(ctx));
  });

  ipcMain.handle("agentshield:connectAiTool", (_event, { toolId, confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing a host config file." };
    }
    return connectAiTool(String(toolId || ""), aiToolsContext(ctx), claudeHookOptions(ctx));
  });

  ipcMain.handle("agentshield:disconnectAiTool", (_event, { toolId, confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing a host config file." };
    }
    return disconnectAiTool(String(toolId || ""), aiToolsContext(ctx), claudeHookOptions(ctx));
  });

  ipcMain.handle("agentshield:repairAiTool", (_event, { toolId, confirmed }) => {
    if (!confirmed) {
      return { ok: false, error: "Confirmation is required before changing a host config file." };
    }
    return repairAiTool(String(toolId || ""), aiToolsContext(ctx), claudeHookOptions(ctx));
  });

  ipcMain.handle("agentshield:testAiToolConnection", async (_event, { toolId }) => {
    return testAiToolConnection(String(toolId || ""), aiToolsContext(ctx), claudeHookOptions(ctx));
  });

  ipcMain.handle("agentshield:runSelfTest", async () => {
    try {
      const result = await runSelfTest({
        apiPort: ctx.apiPort,
        apiKey: ctx.apiKey(),
        samplePaths: ctx.samplePaths,
      });
      return { ok: result.ok, ...result };
    } catch (error) {
      const message = error instanceof Error ? error.message : "Self-test failed.";
      return { ok: false, message, checks: {}, samples: {} };
    }
  });
}