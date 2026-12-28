import assert from "node:assert/strict";
import test from "node:test";
import { chooseStartRoute, shouldResetSetup } from "../src/cli.js";

test("chooseStartRoute opens setup until setupComplete is true", () => {
  assert.equal(chooseStartRoute({ setupComplete: false }), "#/setup");
  assert.equal(chooseStartRoute({ setupComplete: true }), "#/");
});

test("shouldResetSetup honors CLI flags and env toggle", () => {
  assert.equal(shouldResetSetup(["electron", ".", "--reset-setup"], {}), true);
  assert.equal(shouldResetSetup(["electron", ".", "--reset-first-run"], {}), true);
  assert.equal(shouldResetSetup(["electron", "."], { AGENTSHIELD_RESET_SETUP: "1" }), true);
  assert.equal(shouldResetSetup(["electron", "."], {}), false);
});