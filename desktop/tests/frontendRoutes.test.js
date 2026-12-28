import assert from "node:assert/strict";
import test from "node:test";
import { parseHash } from "../../frontend/src/domain/route.js";

test("dashboard routes include setup and connect pages", () => {
  assert.deepEqual(parseHash("#/setup"), { name: "setup" });
  assert.deepEqual(parseHash("#/connect"), { name: "connect" });
});

test("dashboard routes include watched folders and quarantine", () => {
  assert.deepEqual(parseHash("#/watched"), { name: "watched" });
  assert.deepEqual(parseHash("#/quarantine"), { name: "quarantine" });
});