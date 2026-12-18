const DECISIONS = {
  allow: "Allowed",
  flag: "Flagged",
  block: "Blocked",
};

const STATUSES = {
  ok: "OK",
  failed: "Failed",
};

const SEVERITIES = {
  low: "Low",
  medium: "Medium",
  high: "High",
  critical: "Critical",
};

const STRATEGIES = {
  weighted: "Weighted hybrid",
  either_confident: "Either detector confident",
};

export function decisionLabel(value) {
  return labeled(DECISIONS, value, "Unknown decision");
}

export function statusLabel(value) {
  return labeled(STATUSES, value, "Unknown status");
}

export function severityLabel(value) {
  return labeled(SEVERITIES, value, "Unknown severity");
}

export function strategyLabel(value) {
  return labeled(STRATEGIES, value, "Unknown strategy");
}

export function decisionTone(value) {
  const key = normalize(value);
  return DECISIONS[key] ? key : "unknown";
}

export function statusTone(value) {
  const key = normalize(value);
  return key === "failed" ? "failed" : key === "ok" ? "ok" : "unknown";
}

export function severityTone(value) {
  const key = normalize(value);
  return SEVERITIES[key] ? key : "unknown";
}

function labeled(table, value, fallback) {
  const key = normalize(value);
  if (table[key]) return table[key];
  if (key) return `${fallback}: ${key}`;
  return fallback;
}

function normalize(value) {
  return typeof value === "string" ? value.trim().toLowerCase() : "";
}
