import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  APPROVED_FOLDER_HINT,
  assessFolderForApproval,
  isDriveRoot,
  isSecretLikeName,
} from "../src/approvedFolderPolicy.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");

test("assessFolderForApproval rejects repository roots", () => {
  const result = assessFolderForApproval(repoRoot);
  assert.equal(result.ok, false);
  assert.match(result.message, /project|repository/i);
  assert.match(result.message, /dedicated folder/i);
});

test("assessFolderForApproval rejects the user home folder", () => {
  const result = assessFolderForApproval(os.homedir());
  assert.equal(result.ok, false);
  assert.match(result.message, /profile|user/i);
});

test("assessFolderForApproval rejects folders that already contain .env", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-policy-"));
  try {
    fs.writeFileSync(path.join(dir, ".env"), "X=1\n", "utf8");
    const result = assessFolderForApproval(dir);
    assert.equal(result.ok, false);
    assert.match(result.message, /\.env|secret|credential/i);
    assert.ok(result.message.includes(APPROVED_FOLDER_HINT));
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("assessFolderForApproval accepts a clean dedicated folder", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-ok-"));
  try {
    const result = assessFolderForApproval(dir);
    assert.equal(result.ok, true);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("isSecretLikeName covers key material", () => {
  assert.equal(isSecretLikeName("server.pem"), true);
  assert.equal(isSecretLikeName("id_rsa"), true);
  assert.equal(isSecretLikeName("memo.txt"), false);
});

test("isDriveRoot detects Windows drive roots when applicable", () => {
  if (process.platform !== "win32") return;
  assert.equal(isDriveRoot("C:\\"), true);
});