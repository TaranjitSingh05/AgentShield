import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sourceDir = path.join(root, "src");

test("shell source keeps Node out of the window and does not spawn a shell", () => {
  const files = fs.readdirSync(sourceDir).filter((name) => name.endsWith(".js") || name.endsWith(".cjs"));
  assert.ok(files.includes("main.js"));
  assert.ok(files.includes("preload.cjs"));
  const main = fs.readFileSync(path.join(sourceDir, "main.js"), "utf8");
  assert.match(main, /browserWindowOptions/);
  assert.match(main, /stopBackend/);
  assert.match(main, /launchBackend/);
  assert.match(main, /evaluateMcpStatus/);
  assert.doesNotMatch(main, /launchMcp/);
  assert.match(main, /registerDesktopIpc/);
  const preload = fs.readFileSync(path.join(sourceDir, "preload.cjs"), "utf8");
  assert.match(preload, /contextBridge\.exposeInMainWorld/);
  assert.equal(preload.includes("nodeIntegration"), false);
  for (const name of files) {
    const text = fs.readFileSync(path.join(sourceDir, name), "utf8");
    assert.equal(text.includes("nodeIntegration: true"), false, name);
    assert.equal(text.includes("contextIsolation: false"), false, name);
    assert.equal(text.includes("shell: true"), false, name);
    assert.equal(text.includes("desktop-test-key-value"), false, name);
  }
});
