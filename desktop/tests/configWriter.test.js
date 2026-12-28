import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { backupConfigFile, writeConfigFile } from "../src/configWriter.js";

test("backupConfigFile copies an existing config before overwrite", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-backup-"));
  const target = path.join(dir, "mcp.json");
  fs.writeFileSync(target, '{"mcpServers":{}}', "utf8");
  const backup = backupConfigFile(target);
  assert.ok(backup);
  assert.match(backup, /\.agentshield-backup-/);
  assert.equal(fs.readFileSync(backup, "utf8"), '{"mcpServers":{}}');
  writeConfigFile(target, '{"mcpServers":{"agentshield":{}}}\n');
  assert.match(fs.readFileSync(target, "utf8"), /agentshield/);
  assert.equal(backupConfigFile(path.join(dir, "missing.json")), null);
});