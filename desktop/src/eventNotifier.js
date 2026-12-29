import { Notification } from "electron";
import path from "node:path";
import { listPendingApprovals } from "./approvals.js";
import { readMcpAuditTail } from "./mcpAuditReader.js";
import {
  mergeNotificationSettings,
  scanNotificationCopy,
  shouldNotifyApproval,
  shouldNotifyScan,
} from "./notificationPolicy.js";

export function startEventNotifications({
  userData,
  mainWindow,
  dashboardOrigin,
  getNotificationSettings,
  auditLogPath,
}) {
  const seenApprovals = new Set();
  const seenScans = new Set();
  const logPath = auditLogPath || path.join(userData, "logs", "mcp_audit.log");
  for (const row of readMcpAuditTail(logPath, { limit: 40 })) {
    seenScans.add(`${row.timestamp}\t${row.tool}\t${row.sourceLabel}\t${row.decision}`);
  }

  const timer = setInterval(() => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    const settings = mergeNotificationSettings(getNotificationSettings?.());
    pollApprovals(settings);
    pollScans(settings);
  }, 4000);

  function pollApprovals(settings) {
    if (!shouldNotifyApproval(settings)) return;
    const pending = listPendingApprovals(userData);
    for (const item of pending) {
      const id = String(item.id || "");
      if (!id || seenApprovals.has(id)) continue;
      seenApprovals.add(id);
      showNotification({
        title: "AgentShield needs your OK",
        body: `${String(item.action_type || "action")}: ${String(item.summary || item.target || "").slice(0, 160)}`,
        route: "#/approvals",
      });
    }
  }

  function pollScans(settings) {
    const rows = readMcpAuditTail(logPath, { limit: 30 });
    for (const row of rows) {
      const id = `${row.timestamp}\t${row.tool}\t${row.sourceLabel}\t${row.decision}`;
      if (seenScans.has(id)) continue;
      seenScans.add(id);
      const tool = String(row.tool || "").toLowerCase();
      const decision = String(row.decision || "").toLowerCase();
      if (tool === "protection_pause") {
        showNotification({
          title: decision === "paused" ? "Protection paused" : "Protection resumed",
          body:
            decision === "paused"
              ? "AgentShield will keep scanning but will not block until the pause ends."
              : "Blocking and flagging enforcement are active again.",
          route: "#/",
        });
        continue;
      }
      if (!shouldNotifyScan(settings, decision)) continue;
      const copy = scanNotificationCopy(row);
      showNotification({ ...copy, route: "#/history" });
    }
    if (seenScans.size > 500) {
      for (const key of [...seenScans].slice(0, 200)) seenScans.delete(key);
    }
  }

  function showNotification({ title, body, route }) {
    if (!Notification.isSupported()) return;
    const note = new Notification({ title, body });
    note.on("click", () => {
      if (!mainWindow || mainWindow.isDestroyed()) return;
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
      const base = String(dashboardOrigin || "").replace(/\/$/, "");
      if (base && route) {
        const hash = route.startsWith("#") ? route : `#${route}`;
        mainWindow.loadURL(`${base}/${hash}`);
      }
    });
    note.show();
  }

  return () => clearInterval(timer);
}