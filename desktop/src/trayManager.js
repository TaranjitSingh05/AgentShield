import { Tray, Menu, app, nativeImage } from "electron";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { trayImageForStatus, trayTooltipForStatus } from "./trayIcons.js";

export function createTrayManager({ onOpenDashboard, onQuit, getStatus }) {
  const sourceDir = path.dirname(fileURLToPath(import.meta.url));
  const desktopRoot = path.resolve(sourceDir, "..");
  const fallbackIcon = path.join(desktopRoot, "build", "icon.ico");
  let tray = null;

  function ensureTray() {
    if (tray) return tray;
    let image = trayImageForStatus("protected");
    if (image.isEmpty()) {
      image = nativeImage.createFromPath(fallbackIcon);
    }
    tray = new Tray(image);
    tray.setToolTip("AgentShield");
    tray.on("click", () => onOpenDashboard?.());
    tray.setContextMenu(buildMenu());
    return tray;
  }

  function buildMenu() {
    const status = getStatus?.() || {};
    const paused = status.key === "paused";
    return Menu.buildFromTemplate([
      {
        label: paused ? "Protection is paused" : status.title || "AgentShield",
        enabled: false,
      },
      { type: "separator" },
      { label: "Open dashboard", click: () => onOpenDashboard?.() },
      { type: "separator" },
      { label: "Quit AgentShield", click: () => onQuit?.() ?? app.quit() },
    ]);
  }

  function update(status) {
    const instance = ensureTray();
    const key = status?.key === "paused" ? "paused" : status?.key || "protected";
    instance.setImage(trayImageForStatus(key));
    instance.setToolTip(trayTooltipForStatus(status || {}));
    instance.setContextMenu(buildMenu());
  }

  function destroy() {
    if (tray) {
      tray.destroy();
      tray = null;
    }
  }

  return { update, destroy };
}