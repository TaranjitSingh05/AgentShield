import fs from "node:fs";
import path from "node:path";

const CONNECT_STATE_FILE = "connect-tools-state.json";

export function connectStatePath(userData) {
  return path.join(userData, CONNECT_STATE_FILE);
}

export function loadConnectState(userData) {
  const file = connectStatePath(userData);
  if (!fs.existsSync(file)) return { appliedAt: {} };
  try {
    const raw = JSON.parse(fs.readFileSync(file, "utf8"));
    const appliedAt = raw?.appliedAt && typeof raw.appliedAt === "object" ? { ...raw.appliedAt } : {};
    return { appliedAt };
  } catch {
    return { appliedAt: {} };
  }
}

export function markToolApplied(userData, toolId) {
  const file = connectStatePath(userData);
  const state = loadConnectState(userData);
  state.appliedAt[toolId] = new Date().toISOString();
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(state, null, 2)}\n`, "utf8");
  return state;
}

export function clearToolApplied(userData, toolId) {
  const file = connectStatePath(userData);
  const state = loadConnectState(userData);
  delete state.appliedAt[toolId];
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(state, null, 2)}\n`, "utf8");
  return state;
}