import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { credentialsPath, ensureApiKey, readStoredApiKey } from "../src/apiKeyStore.js";

test("ensureApiKey creates credentials under user data and reuses them", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-cred-"));
  assert.equal(readStoredApiKey(dir), "");
  const first = ensureApiKey(dir);
  assert.match(first, /^[a-f0-9]{64}$/);
  assert.equal(fs.existsSync(credentialsPath(dir)), true);
  assert.equal(ensureApiKey(dir), first);
  const parsed = JSON.parse(fs.readFileSync(credentialsPath(dir), "utf8"));
  assert.equal(parsed.apiKey, first);
  assert.equal(parsed.apiKey.includes(".env"), false);
});