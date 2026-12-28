import assert from "node:assert/strict";
import path from "node:path";
import test from "node:test";
import {
  buildAgentshieldMcpServerEntry,
  claudeDesktopConfigPath,
  cursorMcpConfigPath,
  mergeToolConfig,
} from "../src/toolConfigs.js";

test("tool config paths and merge keep absolute python and project paths", () => {
  const home = path.join("C:", "Users", "me");
  const appData = path.join("C:", "Users", "me", "AppData", "Roaming");
  assert.equal(cursorMcpConfigPath(home), path.join(home, ".cursor", "mcp.json"));
  assert.equal(
    claudeDesktopConfigPath(appData),
    path.join(appData, "Claude", "claude_desktop_config.json"),
  );
  const entry = buildAgentshieldMcpServerEntry({
    pythonPath: path.join("C:", "py", "python.exe"),
    projectRoot: path.join("C:", "agentshield"),
    guardEnv: {
      AGENTSHIELD_APPROVED_DIRS: path.join("C:", "docs"),
      AGENTSHIELD_MCP_AUDIT_LOG: path.join("C:", "logs", "mcp.log"),
    },
  });
  assert.equal(path.isAbsolute(entry.command), true);
  assert.equal(path.isAbsolute(entry.cwd), true);
  assert.deepEqual(entry.args, ["-m", "mcp_server"]);
  assert.equal(entry.env.PYTHONPATH, path.join("C:", "agentshield"));
  assert.equal(path.isAbsolute(entry.env.AGENTSHIELD_MCP_SESSION_LOG), true);
  assert.equal(path.isAbsolute(entry.env.AGENTSHIELD_MCP_AUDIT_LOG), true);
  const merged = mergeToolConfig(
    JSON.stringify({ mcpServers: { other: { command: "echo" } } }, null, 2),
    entry,
  );
  const doc = JSON.parse(merged);
  assert.ok(doc.mcpServers.other);
  assert.ok(doc.mcpServers.agentshield);
});