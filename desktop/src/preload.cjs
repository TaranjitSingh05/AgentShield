"use strict";

const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("agentShield", {
  isDesktop: true,
  getSetupState: () => ipcRenderer.invoke("agentshield:getSetupState"),
  pickApprovedFolder: () => ipcRenderer.invoke("agentshield:pickApprovedFolder"),
  completeSetup: (approvedDirs) => ipcRenderer.invoke("agentshield:completeSetup", { approvedDirs }),
  resetSetup: (options) => ipcRenderer.invoke("agentshield:resetSetup", options || {}),
  getServiceStatus: () => ipcRenderer.invoke("agentshield:getServiceStatus"),
  refreshMcpStatus: () => ipcRenderer.invoke("agentshield:refreshMcpStatus"),
  probeMcpGuard: () => ipcRenderer.invoke("agentshield:probeMcpGuard"),
  previewToolConfig: (target) => ipcRenderer.invoke("agentshield:previewToolConfig", { target }),
  applyToolConfig: (payload) => ipcRenderer.invoke("agentshield:applyToolConfig", payload),
  runSelfTest: () => ipcRenderer.invoke("agentshield:runSelfTest"),
});