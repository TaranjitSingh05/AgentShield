import path from "node:path";

export const windowWebPreferences = {
  contextIsolation: true,
  nodeIntegration: false,
  nodeIntegrationInWorker: false,
  nodeIntegrationInSubFrames: false,
  sandbox: true,
  webSecurity: true,
  allowRunningInsecureContent: false,
  spellcheck: false,
};

export function assertSafeWebPreferences(prefs) {
  const problems = [];
  if (prefs.contextIsolation !== true) problems.push("contextIsolation must be true");
  if (prefs.nodeIntegration !== false) problems.push("nodeIntegration must be false");
  if (prefs.nodeIntegrationInWorker !== false) problems.push("nodeIntegrationInWorker must be false");
  if (prefs.nodeIntegrationInSubFrames !== false) problems.push("nodeIntegrationInSubFrames must be false");
  if (prefs.sandbox !== true) problems.push("sandbox must be true");
  if (prefs.webSecurity === false) problems.push("webSecurity must stay on");
  if (prefs.allowRunningInsecureContent === true) problems.push("insecure content must stay off");
  if (problems.length > 0) {
    throw new Error(problems.join("; "));
  }
}

export function browserWindowOptions(preloadPath) {
  if (typeof preloadPath !== "string" || !path.isAbsolute(preloadPath)) {
    throw new Error("The preload script path must be absolute.");
  }
  const webPreferences = { ...windowWebPreferences, preload: preloadPath };
  assertSafeWebPreferences(webPreferences);
  return {
    width: 1200,
    height: 800,
    minWidth: 880,
    minHeight: 640,
    show: false,
    autoHideMenuBar: true,
    backgroundColor: "#14120f",
    webPreferences,
  };
}
