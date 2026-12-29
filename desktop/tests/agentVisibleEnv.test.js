import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { buildAgentVisibleEnv, validateAgentVisibleEnv } from "../src/agentVisibleEnv.js";
import { buildToolServerEnv } from "../src/toolConfigs.js";

test("buildToolServerEnv does not expose userData or control paths", () => {
  const userData = path.join("C:", "Users", "me", "AppData", "Roaming", "AgentShield");
  const projectRoot = path.join("C:", "repo");
  const agentEnv = buildAgentVisibleEnv({
    projectRoot,
    userConfig: { approvedDirs: [path.join("C:", "docs")], mcpUrlFetchEnabled: false },
  });
  const serverEnv = buildToolServerEnv({ projectRoot, agentVisibleEnv: agentEnv });
  const violations = validateAgentVisibleEnv(serverEnv, userData);
  assert.equal(violations.length, 0);
  assert.equal(serverEnv.AGENTSHIELD_PROTECTION_PAUSE_FILE, undefined);
  assert.equal(serverEnv.AGENTSHIELD_HOOK_STATE_DIR, undefined);
  for (const value of Object.values(serverEnv)) {
    assert.equal(String(value).toLowerCase().includes(userData.toLowerCase()), false);
  }
});

test("validateAgentVisibleEnv flags credentials.json in agent-visible values", () => {
  const violations = validateAgentVisibleEnv(
    {
      AGENTSHIELD_APPROVED_DIRS: String.raw`C:\docs\credentials.json`,
    },
    path.join("C:", "hidden-agent-userdata-992"),
  );
  assert.ok(violations.some((item) => item.includes("credentials.json")));
});

test("validateAgentVisibleEnv catches leaked userData paths", () => {
  const userData = path.join("C:", "hidden-agent-userdata-991");
  const violations = validateAgentVisibleEnv(
    {
      AGENTSHIELD_APPROVED_DIRS: path.join(userData, "docs"),
    },
    userData,
  );
  assert.ok(violations.some((item) => item.includes("user data")));
});