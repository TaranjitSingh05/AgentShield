import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { loadUserConfig, saveUserConfig } from "../src/userConfig.js";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const setupPage = path.join(repoRoot, "frontend", "src", "pages", "Setup.jsx");

test("completed setup config is read from userData config.json without touching credentials", () => {
  const dir = fs.mkdtempSync(path.join(fs.realpathSync.native(path.dirname(fileURLToPath(import.meta.url))), "setup-"));
  const folder = path.join(dir, "docs");
  fs.mkdirSync(folder);
  saveUserConfig(dir, { setupComplete: true, approvedDirs: [folder] });
  const loaded = loadUserConfig(dir);
  assert.equal(loaded.setupComplete, true);
  assert.deepEqual(loaded.approvedDirs, [folder]);
  fs.rmSync(dir, { recursive: true, force: true });
});

test("Setup UI does not reference API keys", () => {
  const source = fs.readFileSync(setupPage, "utf8");
  assert.equal(/\bapiKey\b/i.test(source), false);
  assert.equal(/AGENTSHIELD_API_KEY/.test(source), false);
  assert.equal(/credentials\.json/.test(source), false);
});