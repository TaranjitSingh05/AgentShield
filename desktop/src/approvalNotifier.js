import { Notification } from "electron";
import { listPendingApprovals } from "./approvals.js";

export function startApprovalNotifications({ userData, mainWindow, dashboardOrigin }) {
  const seen = new Set();
  const timer = setInterval(() => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    const pending = listPendingApprovals(userData);
    for (const item of pending) {
      const id = String(item.id || "");
      if (!id || seen.has(id)) continue;
      seen.add(id);
      if (!Notification.isSupported()) continue;
      const title = "AgentShield needs your OK";
      const body = `${String(item.action_type || "action")}: ${String(item.summary || item.target || "").slice(0, 160)}`;
      const note = new Notification({ title, body });
      note.on("click", () => {
        if (!mainWindow || mainWindow.isDestroyed()) return;
        if (mainWindow.isMinimized()) mainWindow.restore();
        mainWindow.focus();
        const base = String(dashboardOrigin || "").replace(/\/$/, "");
        if (base) mainWindow.loadURL(`${base}/#/approvals`);
      });
    }
  }, 4000);
  return () => clearInterval(timer);
}