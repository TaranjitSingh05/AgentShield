import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import {
  assessClaudeCodeHooks,
  claudeCodeHooksInstalled,
  mergeClaudeCodeHooks,
  removeClaudeCodeHooks,
} from "../src/claudeCodeHooks.js";

test("mergeClaudeCodeHooks adds PreToolUse and PostToolUse entries", () => {
  const merged = mergeClaudeCodeHooks("{}", {
    pythonPath: "C:\\Python\\python.exe",
    projectRoot: "C:\\repo",
    guardEnv: { AGENTSHIELD_APPROVED_DIRS: "C:\\docs" },
    platform: "win32",
  });
  const doc = JSON.parse(merged);
  assert.ok(Array.isArray(doc.hooks.PreToolUse));
  assert.ok(Array.isArray(doc.hooks.PostToolUse));
  const command = doc.hooks.PreToolUse[0].hooks[0].command;
  assert.match(command, /agentshield_cli/);
  assert.equal(doc.hooks.PreToolUse[0].hooks[0].onFailure, "block");
  assert.equal(claudeCodeHooksInstalled(merged), true);
});

test("assessClaudeCodeHooks reports missing and tampered entries", () => {
  const options = {
    pythonPath: "C:\\Python\\python.exe",
    projectRoot: "C:\\repo",
    hookEnv: { AGENTSHIELD_MCP_URL_FETCH_ENABLED: "0" },
    platform: "win32",
  };
  assert.equal(assessClaudeCodeHooks("{}", options).installed, false);
  const merged = mergeClaudeCodeHooks("{}", options);
  assert.equal(assessClaudeCodeHooks(merged, options).ok, true);
  const tampered = JSON.parse(merged);
  tampered.hooks.PreToolUse[0].matcher = "Bash";
  const status = assessClaudeCodeHooks(JSON.stringify(tampered), options);
  assert.equal(status.ok, false);
  assert.match(status.issue, /matcher was changed/);
});

test("removeClaudeCodeHooks strips AgentShield handlers and keeps others", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-claude-hooks-"));
  const existing = {
    hooks: {
      PreToolUse: [
        {
          matcher: "Bash",
          hooks: [{ type: "command", command: "echo keep-me" }],
        },
      ],
    },
  };
  const merged = mergeClaudeCodeHooks(JSON.stringify(existing), {
    pythonPath: path.join(dir, "python.exe"),
    projectRoot: dir,
    guardEnv: {},
    platform: "win32",
  });
  const removed = removeClaudeCodeHooks(merged);
  const doc = JSON.parse(removed);
  assert.equal(claudeCodeHooksInstalled(removed), false);
  assert.equal(doc.hooks.PreToolUse.length, 1);
  assert.equal(doc.hooks.PreToolUse[0].hooks[0].command, "echo keep-me");
});