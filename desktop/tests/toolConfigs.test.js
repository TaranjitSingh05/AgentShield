import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import { buildAgentVisibleEnv } from "../src/agentVisibleEnv.js";
import {
  buildAgentshieldMcpServerEntry,
  claudeDesktopConfigPath,
  cursorMcpConfigPath,
  mergeToolConfig,
  removeAgentshieldFromConfig,
  serverEntriesMatch,
  withMcpClientId,
} from "../src/toolConfigs.js";

test("tool config paths and merge keep absolute python and project paths", () => {
  const home = path.join("C:", "Users", "me");
  const appData = path.join("C:", "Users", "me", "AppData", "Roaming");
  assert.equal(cursorMcpConfigPath(home), path.join(home, ".cursor", "mcp.json"));
  assert.equal(
    claudeDesktopConfigPath(appData),
    path.join(appData, "Claude", "claude_desktop_config.json"),
  );
  const guardEnv = buildAgentVisibleEnv({
    projectRoot: path.join("C:", "agentshield"),
    userConfig: { approvedDirs: [path.join("C:", "docs")], mcpUrlFetchEnabled: true },
  });
  const entry = buildAgentshieldMcpServerEntry({
    pythonPath: path.join("C:", "py", "python.exe"),
    projectRoot: path.join("C:", "agentshield"),
    guardEnv,
  });
  assert.equal(path.isAbsolute(entry.command), true);
  assert.equal(path.isAbsolute(entry.cwd), true);
  assert.deepEqual(entry.args, ["-m", "mcp_server"]);
  assert.equal(entry.env.PYTHONPATH, path.join("C:", "agentshield"));
  assert.equal(entry.env.AGENTSHIELD_MCP_AUDIT_LOG, undefined);
  assert.equal(entry.env.AGENTSHIELD_PROTECTION_PAUSE_FILE, undefined);
  const merged = mergeToolConfig(
    JSON.stringify({ mcpServers: { other: { command: "echo" } } }, null, 2),
    entry,
  );
  const doc = JSON.parse(merged);
  assert.ok(doc.mcpServers.other);
  assert.ok(doc.mcpServers.agentshield);
});

test("withMcpClientId and removeAgentshieldFromConfig", () => {
  const withId = withMcpClientId({ A: "1" }, "cursor");
  assert.equal(withId.AGENTSHIELD_MCP_CLIENT_ID, "cursor");
  const merged = mergeToolConfig("{}", {
    command: "c",
    args: [],
    cwd: "C:\\repo",
    env: withId,
  });
  const stripped = removeAgentshieldFromConfig(merged);
  const doc = JSON.parse(stripped);
  assert.equal(doc.mcpServers, undefined);
  assert.equal(
    serverEntriesMatch(
      { command: "C:\\a.exe", args: ["-m", "x"], cwd: "C:\\repo", env: {} },
      { command: "C:\\a.exe", args: ["-m", "x"], cwd: "C:\\repo", env: {} },
    ),
    true,
  );
});