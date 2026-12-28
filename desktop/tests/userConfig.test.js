import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { configPath, loadUserConfig, resetUserSetup, saveUserConfig } from "../src/userConfig.js";

test("saveUserConfig stores approved folders and setup flag", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-config-"));
  const folder = path.join(dir, "docs");
  fs.mkdirSync(folder, { recursive: true });
  const saved = saveUserConfig(dir, { setupComplete: true, approvedDirs: [folder] });
  assert.equal(saved.setupComplete, true);
  assert.deepEqual(saved.approvedDirs, [path.resolve(folder)]);
  const loaded = loadUserConfig(dir);
  assert.equal(loaded.setupComplete, true);
  assert.deepEqual(loaded.approvedDirs, [path.resolve(folder)]);
  assert.equal(fs.existsSync(configPath(dir)), true);
});

test("resetUserSetup clears setupComplete and optionally keeps folders", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-config-"));
  const folder = path.join(dir, "docs");
  fs.mkdirSync(folder, { recursive: true });
  saveUserConfig(dir, { setupComplete: true, approvedDirs: [folder] });
  const kept = resetUserSetup(dir, { keepApprovedDirs: true });
  assert.equal(kept.setupComplete, false);
  assert.equal(kept.approvedDirs.length, 1);
  const cleared = resetUserSetup(dir, { keepApprovedDirs: false });
  assert.equal(cleared.setupComplete, false);
  assert.equal(cleared.approvedDirs.length, 0);
});