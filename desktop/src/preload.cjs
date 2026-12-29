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
  previewClaudeCodeHooks: () => ipcRenderer.invoke("agentshield:previewClaudeCodeHooks"),
  applyClaudeCodeHooks: (payload) => ipcRenderer.invoke("agentshield:applyClaudeCodeHooks", payload),
  removeClaudeCodeHooks: (payload) => ipcRenderer.invoke("agentshield:removeClaudeCodeHooks", payload),
  runSelfTest: () => ipcRenderer.invoke("agentshield:runSelfTest"),
  listPendingApprovals: () => ipcRenderer.invoke("agentshield:listPendingApprovals"),
  resolveApproval: (payload) => ipcRenderer.invoke("agentshield:resolveApproval", payload),
  saveActionGuard: (actionGuard) => ipcRenderer.invoke("agentshield:saveActionGuard", { actionGuard }),
  getActionGuardDefaults: () => ipcRenderer.invoke("agentshield:getActionGuardDefaults"),
});