import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { createDashboardServer, isApiPath } from "../src/dashboardServer.js";

const SECRET = "desktop-test-key-value";

function listen(server) {
  return new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => resolve(server.address().port));
  });
}

async function withFixture(run) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-dash-"));
  fs.writeFileSync(path.join(dir, "index.html"), "<!doctype html><title>AgentShield</title>", "utf8");
  fs.mkdirSync(path.join(dir, "assets"));
  fs.writeFileSync(path.join(dir, "assets", "app.js"), "console.log('ok');", "utf8");
  const hits = [];
  const upstream = http.createServer((req, res) => {
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      hits.push({
        url: req.url,
        key: req.headers["x-api-key"] || "",
        body: Buffer.concat(chunks).toString("utf8"),
      });
      res.writeHead(200, {
        "content-type": "application/json; charset=utf-8",
        "x-api-key": req.headers["x-api-key"] || "",
      });
      res.end(JSON.stringify({ ok: true }));
    });
  });
  const apiPort = await listen(upstream);
  const dashboard = createDashboardServer({ dashboardDir: dir, apiPort, apiKey: SECRET });
  const address = await dashboard.listen();
  try {
    await run({ dir, hits, dashboard, address, apiPort });
  } finally {
    await dashboard.close();
    await new Promise((resolve) => upstream.close(resolve));
  }
}

test("api path allowlist matches the dashboard routes", () => {
  assert.equal(isApiPath("/health"), true);
  assert.equal(isApiPath("/scan/text"), true);
  assert.equal(isApiPath("/results/abc"), true);
  assert.equal(isApiPath("/research/comparison"), true);
  assert.equal(isApiPath("/watcher/folders"), true);
  assert.equal(isApiPath("/attention"), true);
  assert.equal(isApiPath("/attention/review-all"), true);
  assert.equal(isApiPath("/settings"), false);
  assert.equal(isApiPath("/healthier"), false);
});

test("dashboard server serves the build and proxies the API without returning the key", async () => {
  await withFixture(async ({ hits, dashboard, address }) => {
    assert.equal(dashboard.server.address().address, "127.0.0.1");
    const page = await fetch(address.url);
    assert.equal(page.status, 200);
    assert.match(await page.text(), /AgentShield/);
    assert.match(page.headers.get("content-security-policy") || "", /script-src 'self'/);
    const health = await fetch(new URL("/health?ready=1", address.url));
    const payload = await health.json();
    assert.equal(payload.ok, true);
    assert.equal(health.headers.get("x-api-key"), null);
    assert.equal(hits[0].url, "/health?ready=1");
    assert.equal(hits[0].key, SECRET);
    const posted = await fetch(new URL("/scan/text", address.url), {
      method: "POST",
      headers: { "content-type": "application/json", "x-api-key": "client-supplied-key" },
      body: JSON.stringify({ text: "hello" }),
    });
    assert.equal(posted.status, 200);
    assert.equal(hits[1].key, "client-supplied-key");
    assert.equal(hits[1].body, JSON.stringify({ text: "hello" }));
    assert.equal((await posted.text()).includes(SECRET), false);
  });
});

test("dashboard server rejects traversal, foreign hosts, and a dead API", async () => {
  await withFixture(async ({ address, apiPort }) => {
    const traversal = await new Promise((resolve, reject) => {
      const req = http.request(
        {
          hostname: "127.0.0.1",
          port: address.port,
          path: "/..%2F..%2Fpackage.json",
          headers: { host: `127.0.0.1:${address.port}` },
        },
        (res) => {
          res.resume();
          resolve(res.statusCode);
        },
      );
      req.on("error", reject);
      req.end();
    });
    assert.equal(traversal, 400);
    const foreign = await new Promise((resolve, reject) => {
      const req = http.request(
        {
          hostname: "127.0.0.1",
          port: address.port,
          path: "/",
          headers: { host: "evil.example" },
        },
        (res) => {
          res.resume();
          resolve(res.statusCode);
        },
      );
      req.on("error", reject);
      req.end();
    });
    assert.equal(foreign, 403);
    const missing = await fetch(new URL("/does-not-exist", address.url));
    assert.equal(missing.status, 404);
    assert.ok(apiPort > 0);
  });
});

test("a stopped API becomes a 502 from the dashboard origin", async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "agentshield-dash-"));
  fs.writeFileSync(path.join(dir, "index.html"), "<!doctype html>", "utf8");
  const dashboard = createDashboardServer({ dashboardDir: dir, apiPort: 9, apiKey: SECRET });
  const address = await dashboard.listen();
  try {
    const response = await fetch(new URL("/health", address.url));
    assert.equal(response.status, 502);
    const body = await response.json();
    assert.equal(body.code, "network");
    assert.equal(JSON.stringify(body).includes(SECRET), false);
  } finally {
    await dashboard.close();
  }
});
