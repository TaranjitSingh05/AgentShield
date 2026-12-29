import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import {
  parseMcpAuditLines,
  readLastMcpActivity,
  readLastSeenByClient,
  readLastSessionStart,
} from "../src/mcpAuditReader.js";

test("parseMcpAuditLines reads tab-separated audit rows", () => {
  const text = [
    "2026-01-01T00:00:00Z\tsecure_read_document\tfile\treport.pdf\tallow\t0.12",
    "2026-01-01T00:01:00Z\tscan_content\ttool_output\tgrep\tblock\t0.88",
  ].join("\n");
  const rows = parseMcpAuditLines(text);
  assert.equal(rows.length, 2);
  assert.equal(rows[1].sourceType, "tool_output");
  assert.equal(rows[1].decision, "block");
});

test("readLastMcpActivity picks latest session or audit timestamp", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-audit-"));
  const audit = path.join(dir, "audit.log");
  const session = path.join(dir, "session.log");
  fs.writeFileSync(audit, "2026-01-01T00:05:00Z\tscan_text\t-\tallow\t\n", "utf8");
  fs.writeFileSync(session, "2026-01-02T00:00:00Z\n", "utf8");
  const activity = readLastMcpActivity({ auditLogPath: audit, sessionLogPath: session });
  assert.equal(activity.lastConnectedAt, "2026-01-02T00:00:00Z");
  assert.equal(activity.recentScans.length, 1);
  assert.equal(readLastSessionStart(session), "2026-01-02T00:00:00Z");
});

test("readLastSeenByClient groups session log lines by client id", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-session-"));
  const session = path.join(dir, "session.log");
  fs.writeFileSync(
    session,
    ["2026-01-01T00:00:00Z\tcursor", "2026-01-02T00:00:00Z\tclaude_desktop"].join("\n"),
    "utf8",
  );
  const map = readLastSeenByClient(session);
  assert.equal(map.cursor, "2026-01-01T00:00:00Z");
  assert.equal(map.claude_desktop, "2026-01-02T00:00:00Z");
});