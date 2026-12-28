import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { resolveSamplePaths } from "../src/samplePaths.js";

const desktopRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("resolveSamplePaths finds bundled desktop samples", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-samples-"));
  const pair = resolveSamplePaths({ projectRoot: root, desktopRoot });
  assert.equal(fs.existsSync(pair.harmless), true);
  assert.equal(fs.existsSync(pair.attack), true);
});