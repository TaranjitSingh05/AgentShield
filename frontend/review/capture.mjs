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
const outDir = path.join(root, "review", "shots");
const port = 4179;
const base = `http://127.0.0.1:${port}/`;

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
  await page.route("**/research/comparison", (route) =>
    json(route, { heldout: null, validation: null, warnings: [], disclaimer: health.disclaimer }),
  );
  await page.route("**/results/scan-allow", (route) => json(route, reports["scan-allow"]));
  await page.route("**/results/scan-flag", (route) => json(route, reports["scan-flag"]));
  await page.route("**/results/scan-block", (route) => json(route, reports["scan-block"]));
  await page.route("**/results?**", (route) => json(route, { total: summaries.length, results: summaries }));
  await page.route("**/results", (route) => json(route, { total: summaries.length, results: summaries }));
}

const shots = [
  { name: "home", hash: "#/", size: [1100, 750] },
  { name: "home", hash: "#/", size: [1440, 900] },
  { name: "block", hash: "#/report/scan-block", size: [1100, 750] },
  { name: "block", hash: "#/report/scan-block", size: [1440, 900] },
  { name: "flag", hash: "#/report/scan-flag", size: [1440, 900] },
  { name: "allow", hash: "#/report/scan-allow", size: [1440, 900] },
  { name: "activity", hash: "#/history", size: [1100, 750] },
  { name: "activity", hash: "#/history", size: [1440, 900] },
  { name: "scan", hash: "#/scan", size: [1100, 750] },
  { name: "quarantine", hash: "#/quarantine", size: [1440, 900] },
];

const server = await preview({
  root,
  preview: { host: "127.0.0.1", port, strictPort: true },
});

try {
  await mkdir(outDir, { recursive: true });
  const browser = await chromium.launch();
  for (const scheme of ["dark", "light"]) {
    for (const shot of shots) {
      if (scheme === "light" && shot.size[0] === 1100) continue;
      const page = await browser.newPage({
        viewport: { width: shot.size[0], height: shot.size[1] },
        colorScheme: scheme,
      });
      await mockApi(page);
      await page.goto(`${base}${shot.hash}`, { waitUntil: "networkidle" });
      await page.waitForTimeout(350);
      const file = `${shot.name}-${shot.size[0]}x${shot.size[1]}-${scheme}.png`;
      await page.screenshot({ path: path.join(outDir, file), fullPage: false });
      await page.close();
    }
  }
  await browser.close();
  console.log(`Wrote screenshots to ${outDir}`);
} finally {
  await server.close();
}
