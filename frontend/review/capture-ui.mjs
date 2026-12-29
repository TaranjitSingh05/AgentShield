import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { preview } from "vite";
import {
  flagged,
  folders,
  health,
  meta,
  quarantine,
  reports,
  stats,
  summaries,
  watcher,
} from "./sampleData.js";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = path.join(root, "review", "ui-shots");
const port = 4181;
const base = `http://127.0.0.1:${port}/`;

const VIEWPORTS = [
  [1000, 700],
  [1480, 990],
];

const mockTools = {
  tools: [
    {
      id: "cursor",
      name: "Cursor",
      status: "connected",
      statusLabel: "Connected",
      installedApp: true,
      configPath: "C:\\Users\\Example\\.cursor\\mcp.json",
      configured: true,
      configHealthy: true,
      parseError: "",
      hookIssue: "",
      repairNeeded: false,
      lastSeenAt: "2026-12-20T10:15:00Z",
      bypass: {
        summary: "Other tools may still read files outside AgentShield.",
        steps: ["Disable extra MCP servers you do not need.", "Use Run Modes where available."],
        docLinks: [{ label: "Cursor MCP docs", url: "https://example.com/cursor" }],
      },
      riskyServers: ["filesystem"],
    },
    {
      id: "claude_desktop",
      name: "Claude Desktop",
      status: "needs_restart",
      statusLabel: "Restart required",
      installedApp: true,
      configPath: "C:\\Users\\Example\\AppData\\Roaming\\Claude\\claude_desktop_config.json",
      configured: true,
      configHealthy: true,
      repairNeeded: true,
      lastSeenAt: null,
      bypass: {
        summary: "Review connectors and extensions.",
        steps: ["Open Claude settings.", "Remove risky connectors."],
        docLinks: [{ label: "Claude Desktop MCP", url: "https://example.com/claude" }],
      },
      riskyServers: [],
    },
    {
      id: "claude_code",
      name: "Claude Code",
      status: "not_connected",
      statusLabel: "Not connected",
      installedApp: true,
      configPath: "C:\\Users\\Example\\.claude\\settings.json",
      configured: false,
      repairNeeded: false,
      lastSeenAt: null,
      bypass: {
        summary: "Hooks only protect routed tool use.",
        steps: ["Install hooks via Connect.", "Restart sessions after changes."],
        docLinks: [{ label: "Claude Code hooks", url: "https://example.com/hooks" }],
      },
    },
  ],
};

function json(route, body, status = 200) {
  return route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify(body),
  });
}

async function mockApi(page) {
  await page.route("**/health", (route) => json(route, health));
  await page.route("**/stats", (route) => json(route, stats));
  await page.route("**/meta", (route) => json(route, meta));
  await page.route("**/watcher/status", (route) => json(route, watcher));
  await page.route("**/watcher/folders", (route) => json(route, folders));
  await page.route("**/watcher/flagged", (route) => json(route, flagged));
  await page.route("**/watcher/quarantine", (route) => json(route, quarantine));
  await page.route("**/attention**", (route) => json(route, { items: [] }));
  await page.route("**/research/comparison", (route) =>
    json(route, { heldout: null, validation: null, warnings: [], disclaimer: health.disclaimer }),
  );
  await page.route("**/results/**", (route) => {
    const id = decodeURIComponent(route.request().url().split("/results/")[1] || "").split("?")[0];
    if (reports[id]) return json(route, reports[id]);
    return json(route, { error: "Not found" }, 404);
  });
  await page.route("**/results?**", (route) => json(route, { total: summaries.length, results: summaries }));
  await page.route("**/results", (route) => json(route, { total: summaries.length, results: summaries }));
}

async function installDesktopBridge(page, { tourComplete = false, toolsPayload = mockTools } = {}) {
  await page.addInitScript(({ complete, tools }) => {
    window.__mockTools = tools;
    window.agentShield = {
      isDesktop: true,
      getSetupState: async () => ({
        setupComplete: true,
        tourComplete: complete,
        protectionPauseSummary: { paused: false, caption: "" },
      }),
      setTourComplete: async () => ({ ok: true, tourComplete: true }),
      getServiceStatus: async () => ({ backend: { status: "ready" }, mcp: { status: "ready" } }),
      getProtectionPause: async () => ({ summary: { paused: false, caption: "" } }),
      onProtectionChanged: () => () => {},
      listAiTools: async () => window.__mockTools,
      previewAiToolConnect: async () => ({ ok: true, text: "{}", exists: false, restartHint: "Restart the app." }),
      connectAiTool: async () => ({ ok: true }),
      disconnectAiTool: async () => ({ ok: true, removed: true }),
      repairAiTool: async () => ({ ok: true }),
      testAiToolConnection: async () => ({ ok: true, message: "Probe ok", tools: [{ name: "scan_text" }] }),
    };
  }, { complete: tourComplete, tools: toolsPayload });
}

const server = await preview({
  root,
  preview: { host: "127.0.0.1", port, strictPort: true },
});

try {
  await mkdir(outDir, { recursive: true });
  const browser = await chromium.launch();

  for (const [width, height] of VIEWPORTS) {
    const page = await browser.newPage({ viewport: { width, height }, colorScheme: "dark" });
    await mockApi(page);
    await installDesktopBridge(page, { tourComplete: false });
    await page.goto(`${base}#/`, { waitUntil: "networkidle" });
    await page.waitForSelector(".tour-card", { timeout: 8000 });
    for (let step = 0; step < 5; step += 1) {
      await page.waitForTimeout(350);
      await page.screenshot({
        path: path.join(outDir, `tour-step${step + 1}-${width}x${height}.png`),
        fullPage: false,
      });
      if (step < 4) {
        await page.locator(".tour-card button", { hasText: "Next" }).click();
      }
    }
    await page.close();
  }

  for (const [width, height] of VIEWPORTS) {
    const page = await browser.newPage({ viewport: { width, height }, colorScheme: "dark" });
    await mockApi(page);
    await installDesktopBridge(page, { tourComplete: true, toolsPayload: mockTools });
    await page.goto(`${base}#/connect`, { waitUntil: "networkidle" });
    await page.waitForSelector(".connect-tool-card", { timeout: 12000 });
    await page.waitForTimeout(400);
    await page.screenshot({
      path: path.join(outDir, `connect-${width}x${height}.png`),
      fullPage: false,
    });
    await page.close();
  }

  await browser.close();
  console.log(`Wrote UI screenshots to ${outDir}`);
} finally {
  await server.close();
}