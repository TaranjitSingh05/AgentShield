import fs from "node:fs";
import path from "node:path";

export const DEFAULT_ACTION_GUARD = {
  enabled: true,
  approvalTimeoutSec: 300,
  taintedOutbound: "require_approval",
  taintedDestructive: "deny",
  taintedOther: "require_approval",
};

export function policyFilePath(userData) {
  return path.join(userData, "action_guard_policy.json");
}

export function approvalsFilePath(userData) {
  return path.join(userData, "action_approvals.json");
}

export function denylistFilePath(userData) {
  return path.join(userData, "action_guard_denylist.json");
}

export function normalizeActionGuardConfig(raw) {
  const base = { ...DEFAULT_ACTION_GUARD };
  if (!raw || typeof raw !== "object") return base;
  return {
    enabled: raw.enabled !== false,
    approvalTimeoutSec: positiveInt(raw.approvalTimeoutSec, base.approvalTimeoutSec, 5),
    taintedOutbound: effect(raw.taintedOutbound, base.taintedOutbound),
    taintedDestructive: effect(raw.taintedDestructive, base.taintedDestructive),
    taintedOther: effect(raw.taintedOther, base.taintedOther),
  };
}

function positiveInt(value, fallback, minimum) {
  const n = Number(value);
  if (!Number.isFinite(n) || n < minimum) return fallback;
  return Math.floor(n);
}

function effect(value, fallback) {
  const text = String(value || "").trim().toLowerCase();
  if (text === "allow" || text === "deny" || text === "require_approval") return text;
  if (text === "approval" || text === "approve") return "require_approval";
  return fallback;
}

export function writeActionGuardPolicyFile(userData, policy) {
  const file = policyFilePath(userData);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(policy, null, 2)}\n`, "utf8");
}

export function mergeUserConfigActionGuard(config) {
  return normalizeActionGuardConfig(config?.actionGuard);
}