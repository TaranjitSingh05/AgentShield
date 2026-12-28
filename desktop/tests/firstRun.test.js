import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sourceDir = path.join(root, "src");

test("desktop shell generates keys in app data and exposes a safe preload bridge", () => {
  const main = fs.readFileSync(path.join(sourceDir, "main.js"), "utf8");
  assert.match(main, /ensureApiKey/);
  assert.equal(/\.env["']/.test(main), false);
  const preload = fs.readFileSync(path.join(sourceDir, "preload.cjs"), "utf8");
  assert.match(preload, /contextBridge/);
  assert.equal(preload.includes("process.env"), false);
  const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
  const files = JSON.stringify(pkg.build?.files || []);
  assert.equal(files.includes(".env"), false);
});