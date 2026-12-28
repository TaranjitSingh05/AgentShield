import fs from "node:fs";

const MAX_RECENT = 10;

/**
 * Parse tab-separated MCP audit lines (no file contents; safe to display).
 * Format: timestamp, tool, file_name, decision, risk_score
 */
export function parseMcpAuditLines(text) {
  const rows = [];
  for (const line of String(text || "").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const parts = trimmed.split("\t");
    if (parts.length < 4) continue;
    const [timestamp, tool, fileName, decision, riskScore = ""] = parts;
    rows.push({
      timestamp: timestamp.trim(),
      tool: tool.trim(),
      fileName: fileName.trim(),
      decision: decision.trim(),
      riskScore: riskScore.trim(),
    });
  }
  return rows;
}

export function readMcpAuditTail(auditLogPath, { limit = MAX_RECENT } = {}) {
  if (!auditLogPath || !fs.existsSync(auditLogPath)) {
    return [];
  }
  try {
    const text = fs.readFileSync(auditLogPath, "utf8");
    const all = parseMcpAuditLines(text);
    return all.slice(-Math.max(1, limit));
  } catch {
    return [];
  }
}

export function readLastSessionStart(sessionLogPath) {
  if (!sessionLogPath || !fs.existsSync(sessionLogPath)) return null;
  try {
    const text = fs.readFileSync(sessionLogPath, "utf8");
    const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
    return lines.length ? lines[lines.length - 1] : null;
  } catch {
    return null;
  }
}

export function readLastMcpActivity({ auditLogPath, sessionLogPath }) {
  const recentScans = readMcpAuditTail(auditLogPath);
  const sessionAt = readLastSessionStart(sessionLogPath);
  const lastAuditAt = recentScans.length ? recentScans[recentScans.length - 1].timestamp : null;
  const lastConnectedAt = pickLatestTimestamp(sessionAt, lastAuditAt);
  return { lastConnectedAt, recentScans };
}

function pickLatestTimestamp(a, b) {
  if (!a) return b || null;
  if (!b) return a || null;
  return a >= b ? a : b;
}