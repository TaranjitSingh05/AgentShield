import fs from "node:fs";
import path from "node:path";
import { DEFAULT_ACTION_GUARD, mergeUserConfigActionGuard, writeActionGuardPolicyFile } from "./actionGuard.js";
import { defaultNotificationSettings, mergeNotificationSettings } from "./notificationPolicy.js";

const CONFIG_FILE = "config.json";

export function configPath(userData) {
  return path.join(userData, CONFIG_FILE);
}

export function defaultUserConfig() {
  return {
    setupComplete: false,
    approvedDirs: [],
    mcpUrlFetchEnabled: false,
    actionGuard: { ...DEFAULT_ACTION_GUARD },
    notifications: defaultNotificationSettings(),
    tourComplete: false,
    launchAtLogin: false,
  };
}

export function loadUserConfig(userData) {
  const file = configPath(userData);
  if (!fs.existsSync(file)) return defaultUserConfig();
  try {
    const raw = JSON.parse(fs.readFileSync(file, "utf8"));
    const approvedDirs = Array.isArray(raw.approvedDirs)
      ? raw.approvedDirs.filter((entry) => typeof entry === "string" && entry.trim())
      : [];
    return {
      setupComplete: Boolean(raw.setupComplete),
      approvedDirs: approvedDirs.map((entry) => path.resolve(entry.trim())),
      mcpUrlFetchEnabled: Boolean(raw.mcpUrlFetchEnabled),
      actionGuard: mergeUserConfigActionGuard(raw),
      notifications: mergeNotificationSettings(raw.notifications),
      tourComplete: Boolean(raw.tourComplete),
      launchAtLogin: Boolean(raw.launchAtLogin),
    };
  } catch {
    return defaultUserConfig();
  }
}

export function saveUserConfig(userData, config) {
  const next = {
    setupComplete: Boolean(config.setupComplete),
    approvedDirs: Array.isArray(config.approvedDirs)
      ? config.approvedDirs.map((entry) => path.resolve(String(entry)))
      : [],
    mcpUrlFetchEnabled: Boolean(config.mcpUrlFetchEnabled),
    actionGuard: mergeUserConfigActionGuard(config),
    notifications: mergeNotificationSettings(config.notifications),
    tourComplete: Boolean(config.tourComplete),
    launchAtLogin: Boolean(config.launchAtLogin),
  };
  fs.mkdirSync(userData, { recursive: true });
  fs.writeFileSync(configPath(userData), JSON.stringify(next, null, 2), "utf8");
  writeActionGuardPolicyFile(userData, next.actionGuard);
  return next;
}

/** Clear the first-run flag so the setup wizard shows again (folders optional). */
export function resetUserSetup(userData, { keepApprovedDirs = true } = {}) {
  const current = loadUserConfig(userData);
  return saveUserConfig(userData, {
    ...current,
    setupComplete: false,
    approvedDirs: keepApprovedDirs ? current.approvedDirs : [],
  });
}