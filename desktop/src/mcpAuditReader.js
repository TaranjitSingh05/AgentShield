import fs from "node:fs";

const MAX_RECENT = 10;
const KNOWN_SOURCE_TYPES = new Set(["file", "web", "tool_output", "text", "email", "listing"]);

/**
 * Parse tab-separated MCP audit lines (no file contents; safe to display).
 * New format: timestamp, tool, source_type, source_label, decision, risk_score
 * Legacy format: timestamp, tool, file_name, decision, risk_score
 */
export function parseMcpAuditLines(text) {
  const rows = [];
  for (const line of String(text || "").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const parts = trimmed.split("\t");
    if (parts.length < 4) continue;
    const toolName = parts[1].trim().toLowerCase();
    const sourceToken = parts[2].trim().toLowerCase();
    if (
      parts.length >= 6 &&
      (KNOWN_SOURCE_TYPES.has(sourceToken) || toolName === "check_action")
    ) {
      const [timestamp, tool, sourceType, sourceLabel, decision, riskScore = ""] = parts;
      rows.push({
        timestamp: timestamp.trim(),
        tool: tool.trim(),
        sourceType: sourceType.trim(),
        sourceLabel: sourceLabel.trim(),
        decision: decision.trim(),
        riskScore: riskScore.trim(),
        fileName: sourceLabel.trim(),
      });
      continue;
    }
    const [timestamp, tool, legacyLabel, decision, riskScore = ""] = parts;
    const sourceType = inferLegacySourceType(tool.trim(), legacyLabel.trim());
    rows.push({
      timestamp: timestamp.trim(),
      tool: tool.trim(),
      sourceType,
      sourceLabel: legacyLabel.trim(),
      decision: decision.trim(),
      riskScore: riskScore.trim(),
      fileName: legacyLabel.trim(),
    });
  }
  return rows;
}

function inferLegacySourceType(tool, label) {
  if (tool === "secure_read_document") return "file";
  if (tool === "secure_fetch_url") return "web";
  if (tool === "list_approved_documents") return "listing";
  if (tool === "scan_content") return "text";
  if (label && label !== "-") return "file";
  return "text";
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

export function parseSessionLogLine(line) {
  const trimmed = String(line || "").trim();
  if (!trimmed) return null;
  const parts = trimmed.split("\t");
  const timestamp = parts[0].trim();
  const clientId = parts.length > 1 ? parts[1].trim() : "";
  return { timestamp, clientId };
}

export function readSessionLogEntries(sessionLogPath) {
  if (!sessionLogPath || !fs.existsSync(sessionLogPath)) return [];
  try {
    const text = fs.readFileSync(sessionLogPath, "utf8");
    return text
      .split(/\r?\n/)
      .map((line) => parseSessionLogLine(line))
      .filter(Boolean);
  } catch {
    return [];
  }
}

export function readLastSessionStart(sessionLogPath) {
  const entries = readSessionLogEntries(sessionLogPath);
  if (!entries.length) return null;
  return entries[entries.length - 1].timestamp;
}

export function readLastSeenByClient(sessionLogPath) {
  const byClient = {};
  for (const entry of readSessionLogEntries(sessionLogPath)) {
    const key = entry.clientId || "_unknown";
    const previous = byClient[key];
    if (!previous || entry.timestamp >= previous) {
      byClient[key] = entry.timestamp;
    }
  }
  return byClient;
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