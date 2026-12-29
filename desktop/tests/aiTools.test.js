import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import {
  connectAiTool,
  describeToolCard,
  detectToolInstalled,
  disconnectAiTool,
  previewAiToolConnect,
  resolveToolStatus,
  TOOL_STATUS,
} from "../src/aiTools.js";
import { buildAgentVisibleEnv } from "../src/agentVisibleEnv.js";

function tmpLayout() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-aitools-"));
  const home = path.join(root, "home");
  const userData = path.join(root, "userdata");
  const configDir = path.join(home, ".cursor");
  fs.mkdirSync(configDir, { recursive: true });
  const pythonPath = path.join(root, "python.exe");
  fs.writeFileSync(pythonPath, "", "utf8");
  const projectRoot = path.join(root, "repo");
  fs.mkdirSync(projectRoot, { recursive: true });
  return { root, home, userData, configDir, pythonPath, projectRoot };
}

function hookOptions(projectRoot, pythonPath) {
  const guardEnv = buildAgentVisibleEnv({
    projectRoot,
    userConfig: { approvedDirs: [path.join(projectRoot, "docs")], mcpUrlFetchEnabled: false },
  });
  return {
    pythonPath,
    projectRoot,
    hookEnv: { ...guardEnv, AGENTSHIELD_MCP_CLIENT_ID: "claude_code" },
    guardEnv: { ...guardEnv, AGENTSHIELD_MCP_CLIENT_ID: "claude_code" },
    platform: process.platform,
  };
}

test("resolveToolStatus maps installed / configured / last seen", () => {
  assert.equal(
    resolveToolStatus({
      toolId: "cursor",
      installedApp: false,
      configured: false,
      configHealthy: false,
      lastSeenAt: null,
      appliedAt: null,
    }),
    TOOL_STATUS.NOT_INSTALLED,
  );
  assert.equal(
    resolveToolStatus({
      toolId: "cursor",
      installedApp: true,
      configured: false,
      configHealthy: false,
      lastSeenAt: null,
      appliedAt: null,
    }),
    TOOL_STATUS.NOT_CONNECTED,
  );
  assert.equal(
    resolveToolStatus({
      toolId: "cursor",
      installedApp: true,
      configured: true,
      configHealthy: true,
      lastSeenAt: "2026-01-02T00:00:00Z",
      appliedAt: "2026-01-01T00:00:00Z",
    }),
    TOOL_STATUS.CONNECTED,
  );
  assert.equal(
    resolveToolStatus({
      toolId: "cursor",
      installedApp: true,
      configured: true,
      configHealthy: true,
      lastSeenAt: null,
      appliedAt: "2026-01-01T00:00:00Z",
    }),
    TOOL_STATUS.NEEDS_RESTART,
  );
});

test("connect and disconnect use temporary cursor mcp.json only", () => {
  const layout = tmpLayout();
  const mcpPath = path.join(layout.configDir, "mcp.json");
  const originalHomedir = os.homedir;
  os.homedir = () => layout.home;

  const detectOptions = { homeDir: layout.home, localAppData: layout.root };
  const ctx = {
    userData: layout.userData,
    pythonPath: layout.pythonPath,
    projectRoot: layout.projectRoot,
    detectOptions,
    userConfig: {
      setupComplete: true,
      approvedDirs: [path.join(layout.projectRoot, "docs")],
      mcpUrlFetchEnabled: false,
    },
  };

  try {
    assert.equal(detectToolInstalled("cursor", detectOptions), true);

    const preview = previewAiToolConnect("cursor", ctx, hookOptions(layout.projectRoot, layout.pythonPath));
    assert.equal(preview.ok, true);
    assert.equal(preview.configPath, mcpPath);
    assert.match(preview.text, /agentshield/);
    assert.match(preview.text, /AGENTSHIELD_MCP_CLIENT_ID/);

    const connected = connectAiTool("cursor", ctx, hookOptions(layout.projectRoot, layout.pythonPath));
    assert.equal(connected.ok, true);
    assert.ok(fs.existsSync(mcpPath));
    const saved = JSON.parse(fs.readFileSync(mcpPath, "utf8"));
    assert.ok(saved.mcpServers.agentshield);

    const card = describeToolCard("cursor", ctx, hookOptions(layout.projectRoot, layout.pythonPath));
    assert.equal(card.configured, true);
    assert.equal(card.status, TOOL_STATUS.NEEDS_RESTART);

    const disconnected = disconnectAiTool("cursor", ctx, hookOptions(layout.projectRoot, layout.pythonPath));
    assert.equal(disconnected.ok, true);
    assert.equal(disconnected.removed, true);
    const after = JSON.parse(fs.readFileSync(mcpPath, "utf8"));
    assert.equal(after.mcpServers?.agentshield, undefined);
  } finally {
    os.homedir = originalHomedir;
    fs.rmSync(layout.root, { recursive: true, force: true });
  }
});