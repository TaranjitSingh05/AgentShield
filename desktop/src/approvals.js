import fs from "node:fs";
import path from "node:path";
import { approvalsFilePath } from "./actionGuard.js";
import { ensureControlSecret, signPayload } from "./controlIntegrity.js";

function emptyStore() {
  return { version: 1, pending: [], responses: {} };
}

export function readApprovalsStore(userData) {
  const file = approvalsFilePath(userData);
  if (!fs.existsSync(file)) return emptyStore();
  try {
    const raw = JSON.parse(fs.readFileSync(file, "utf8"));
    if (!raw || typeof raw !== "object") return emptyStore();
    return {
      version: raw.version || 1,
      pending: Array.isArray(raw.pending) ? raw.pending : [],
      responses: raw.responses && typeof raw.responses === "object" ? raw.responses : {},
    };
  } catch {
    return emptyStore();
  }
}

export function writeApprovalsStore(userData, store) {
  const file = approvalsFilePath(userData);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(store, null, 2)}\n`, "utf8");
}

export function listPendingApprovals(userData) {
  const store = readApprovalsStore(userData);
  return store.pending.filter((item) => item && typeof item === "object");
}

export function resolveApproval(userData, requestId, { decision, alwaysDeny = false }) {
  const store = readApprovalsStore(userData);
  const pending = Array.isArray(store.pending) ? store.pending : [];
  let found = null;
  const remaining = [];
  for (const raw of pending) {
    if (!raw || typeof raw !== "object") continue;
    if (String(raw.id) === String(requestId) && !found) {
      found = raw;
      continue;
    }
    remaining.push(raw);
  }
  if (!found) return false;
  const responses = store.responses && typeof store.responses === "object" ? store.responses : {};
  const secret = ensureControlSecret(userData);
  const unsigned = {
    decision,
    always_deny: Boolean(alwaysDeny),
    resolved_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    action_type: found.action_type,
    target: found.target,
  };
  responses[String(requestId)] = { ...unsigned, mac: signPayload(unsigned, secret) };
  writeApprovalsStore(userData, { ...store, pending: remaining, responses });
  return true;
}