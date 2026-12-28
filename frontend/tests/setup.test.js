import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { resolveSetupView } from "../src/domain/setup.js";
import { chooseStartRoute } from "../../desktop/src/cli.js";

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("resolveSetupView shows wizard on first run", () => {
  assert.equal(resolveSetupView({ loaded: true, setupComplete: false, wizardActive: false }), "wizard");
  assert.equal(resolveSetupView({ loaded: true, setupComplete: false, wizardActive: true }), "wizard");
});

test("resolveSetupView keeps completed setup on summary until user re-runs wizard", () => {
  assert.equal(resolveSetupView({ loaded: true, setupComplete: true, wizardActive: false }), "complete");
  assert.equal(resolveSetupView({ loaded: true, setupComplete: true, wizardActive: true }), "wizard");
});

test("chooseStartRoute still opens setup automatically before completion", () => {
  assert.equal(chooseStartRoute({ setupComplete: false }), "#/setup");
  assert.equal(chooseStartRoute({ setupComplete: true }), "#/");
});

test("Setup page does not redirect away when setup is already complete", () => {
  const source = fs.readFileSync(path.join(frontendRoot, "src", "pages", "Setup.jsx"), "utf8");
  assert.equal(source.includes('openRoute("#/")'), false);
});