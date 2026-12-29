import fs from "node:fs";
import path from "node:path";
import {
  DEFAULT_ACTION_GUARD,
  mergeUserConfigActionGuard,
  writeActionGuardPolicyFile,
} from "./actionGuard.js";
import {
  ensureControlSecret,
  signPayload,
  writeApprovedDirsSnapshot,
  writeSignedJsonFile,
} from "./controlIntegrity.js";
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

function readSignedPayload(userData, file) {
  if (!fs.existsSync(file)) return null;
  const secret = ensureControlSecret(userData);
  try {
    const raw = JSON.parse(fs.readFileSync(file, "utf8"));
    if (raw?.payload && raw?.mac) {
      if (signPayload(raw.payload, secret) !== raw.mac) return null;
      return raw.payload;
    }
    return raw;
  } catch {
    return null;
  }
}

export function loadUserConfig(userData) {
  const file = configPath(userData);
  const raw = readSignedPayload(userData, file);
  if (!raw) return defaultUserConfig();
  try {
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
  const secret = ensureControlSecret(userData);
  writeSignedJsonFile(configPath(userData), next, secret);
  writeActionGuardPolicyFile(userData, next.actionGuard);
  writeApprovedDirsSnapshot(userData, next.approvedDirs, secret);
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