import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { applyEnvFile, parseEnvLine, redactLine } from "../src/envFile.js";

test("parseEnvLine reads simple assignments and ignores comments", () => {
  assert.deepEqual(parseEnvLine("AGENTSHIELD_API_KEY=abc"), {
    key: "AGENTSHIELD_API_KEY",
    value: "abc",
  });
  assert.deepEqual(parseEnvLine('export AGENTSHIELD_MODEL_NAME="gpt 4"'), {
    key: "AGENTSHIELD_MODEL_NAME",
    value: "gpt 4",
  });
  assert.deepEqual(parseEnvLine("AGENTSHIELD_API_KEY=abc # note"), {
    key: "AGENTSHIELD_API_KEY",
    value: "abc",
  });
  assert.equal(parseEnvLine("# comment"), null);
  assert.equal(parseEnvLine("not a pair"), null);
});

test("applyEnvFile fills missing keys and does not override existing ones", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-env-"));
  const file = path.join(dir, ".env");
  fs.writeFileSync(file, "AGENTSHIELD_API_KEY=from-file\nAGENTSHIELD_MODEL_PROVIDER=openai\n", "utf8");
  const env = { AGENTSHIELD_API_KEY: "already-set" };
  applyEnvFile(file, env);
  assert.equal(env.AGENTSHIELD_API_KEY, "already-set");
  assert.equal(env.AGENTSHIELD_MODEL_PROVIDER, "openai");
  applyEnvFile(path.join(dir, "missing.env"), env);
});

test("redactLine removes secret values from log text", () => {
  const secret = "desktop-test-key-value";
  const line = redactLine(`starting AGENTSHIELD_API_KEY=${secret} token=${secret}`, [secret]);
  assert.equal(line.includes(secret), false);
  assert.match(line, /\[redacted\]/);
});
