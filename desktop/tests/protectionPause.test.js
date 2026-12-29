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

test("manual pause has no until", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-pause-"));
  writeProtectionPauseFile(dir, { paused: true, until: null, note: "manual" });
  const summary = protectionPauseSummary(readProtectionPauseFile(dir));
  assert.match(summary.caption, /Until you turn protection back on/i);
});