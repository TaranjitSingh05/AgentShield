import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { browserWindowOptions, windowWebPreferences } from "../src/windowOptions.js";

test("the dashboard window keeps context isolation on and Node integration off", () => {
  const preload = path.resolve("preload.cjs");
  const options = browserWindowOptions(preload);
  assert.equal(options.webPreferences.contextIsolation, true);
  assert.equal(options.webPreferences.nodeIntegration, false);
  assert.equal(options.webPreferences.nodeIntegrationInWorker, false);
  assert.equal(options.webPreferences.nodeIntegrationInSubFrames, false);
  assert.equal(options.webPreferences.sandbox, true);
  assert.equal(options.webPreferences.webSecurity, true);
  assert.equal(options.webPreferences.allowRunningInsecureContent, false);
  assert.equal(options.webPreferences.preload, preload);
  assert.equal(windowWebPreferences.nodeIntegration, false);
});

test("a relative preload path is rejected", () => {
  assert.throws(() => browserWindowOptions("preload.cjs"), /absolute/);
});
