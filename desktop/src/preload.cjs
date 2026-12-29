"use strict";

const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("agentShield", {
  isDesktop: true,
  getSetupState: () => ipcRenderer.invoke("agentshield:getSetupState"),
  saveMcpUrlFetch: (enabled) => ipcRenderer.invoke("agentshield:saveMcpUrlFetch", { enabled }),
  pickApprovedFolder: () => ipcRenderer.invoke("agentshield:pickApprovedFolder"),
  pickWatchedFolder: () => ipcRenderer.invoke("agentshield:pickWatchedFolder"),
  completeSetup: (approvedDirs) => ipcRenderer.invoke("agentshield:completeSetup", { approvedDirs }),
  resetSetup: (options) => ipcRenderer.invoke("agentshield:resetSetup", options || {}),
  getServiceStatus: () => ipcRenderer.invoke("agentshield:getServiceStatus"),
  refreshMcpStatus: () => ipcRenderer.invoke("agentshield:refreshMcpStatus"),
  probeMcpGuard: () => ipcRenderer.invoke("agentshield:probeMcpGuard"),
  previewToolConfig: (target) => ipcRenderer.invoke("agentshield:previewToolConfig", { target }),
  applyToolConfig: (payload) => ipcRenderer.invoke("agentshield:applyToolConfig", payload),
  listAiTools: () => ipcRenderer.invoke("agentshield:listAiTools"),
  previewAiToolConnect: (toolId) => ipcRenderer.invoke("agentshield:previewAiToolConnect", { toolId }),
  connectAiTool: (payload) => ipcRenderer.invoke("agentshield:connectAiTool", payload),
  disconnectAiTool: (payload) => ipcRenderer.invoke("agentshield:disconnectAiTool", payload),
  repairAiTool: (payload) => ipcRenderer.invoke("agentshield:repairAiTool", payload),
  testAiToolConnection: (toolId) => ipcRenderer.invoke("agentshield:testAiToolConnection", { toolId }),
  getClaudeCodeHookStatus: () => ipcRenderer.invoke("agentshield:getClaudeCodeHookStatus"),
  previewClaudeCodeHooks: () => ipcRenderer.invoke("agentshield:previewClaudeCodeHooks"),
  applyClaudeCodeHooks: (payload) => ipcRenderer.invoke("agentshield:applyClaudeCodeHooks", payload),
  repairClaudeCodeHooks: (payload) => ipcRenderer.invoke("agentshield:repairClaudeCodeHooks", payload),
  removeClaudeCodeHooks: (payload) => ipcRenderer.invoke("agentshield:removeClaudeCodeHooks", payload),
  runSelfTest: () => ipcRenderer.invoke("agentshield:runSelfTest"),
  listPendingApprovals: () => ipcRenderer.invoke("agentshield:listPendingApprovals"),
  resolveApproval: (payload) => ipcRenderer.invoke("agentshield:resolveApproval", payload),
  saveActionGuard: (actionGuard) => ipcRenderer.invoke("agentshield:saveActionGuard", { actionGuard }),
  getActionGuardDefaults: () => ipcRenderer.invoke("agentshield:getActionGuardDefaults"),
  getProtectionPause: () => ipcRenderer.invoke("agentshield:getProtectionPause"),
  setProtectionPause: (preset) => ipcRenderer.invoke("agentshield:setProtectionPause", { preset }),
  resumeProtection: () => ipcRenderer.invoke("agentshield:resumeProtection"),
  saveNotificationSettings: (settings) =>
    ipcRenderer.invoke("agentshield:saveNotificationSettings", settings),
  setTourComplete: (complete) => ipcRenderer.invoke("agentshield:setTourComplete", { complete }),
  setLaunchAtLogin: (enabled) => ipcRenderer.invoke("agentshield:setLaunchAtLogin", { enabled }),
  onProtectionChanged: (listener) => {
    const channel = "agentshield:protection-changed";
    const handler = (_event, payload) => listener(payload);
    ipcRenderer.on(channel, handler);
    return () => ipcRenderer.removeListener(channel, handler);
  },
});