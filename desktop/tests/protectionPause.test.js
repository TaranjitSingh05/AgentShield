import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";

import {
  pauseUntilForPreset,
  protectionPauseSummary,
  readProtectionPauseFile,
  writeProtectionPauseFile,
} from "../src/protectionPause.js";

test("pause presets write and read back", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-pause-"));
  const until = pauseUntilForPreset("15m");
  assert.ok(until > Date.now());
  writeProtectionPauseFile(dir, { paused: true, until, note: "15m" });
  const state = readProtectionPauseFile(dir);
  assert.equal(state.paused, true);
  assert.equal(state.until, until);
  const summary = protectionPauseSummary(state);
  assert.match(summary.label, /paused/i);
});

test("tampered pause file is ignored", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-pause-"));
  const until = pauseUntilForPreset("15m");
  writeProtectionPauseFile(dir, { paused: true, until, note: "15m" });
  const file = path.join(dir, "protection_pause.json");
  const raw = JSON.parse(fs.readFileSync(file, "utf8"));
  raw.mac = "0".repeat(64);
  fs.writeFileSync(file, JSON.stringify(raw, null, 2), "utf8");
  const state = readProtectionPauseFile(dir);
  assert.equal(state.paused, false);
});

test("pause without expiry cannot be written", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-pause-"));
  assert.throws(() => writeProtectionPauseFile(dir, { paused: true, until: null, note: "manual" }));
});