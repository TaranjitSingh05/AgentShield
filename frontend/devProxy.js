import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

export function apiProxyTarget() {
  const config = fs.readFileSync(path.join(root, "backend", "config.py"), "utf8");
  const host = /BIND_HOST\s*=\s*"([^"]+)"/.exec(config)?.[1];
  const fallback = /DEFAULT_PORT\s*=\s*(\d+)/.exec(config)?.[1];
  const fromEnv = (process.env.AGENTSHIELD_PORT || "").trim();
  const port = /^\d+$/.test(fromEnv) ? fromEnv : fallback;
  if (!host || !port) {
    throw new Error("Could not read BIND_HOST and DEFAULT_PORT from backend/config.py");
  }
  return `http://${host}:${port}`;
}

export function forwardApiKey(proxy) {
  proxy.on("proxyReq", (proxyReq, req) => {
    const headers = req.headers || {};
    if (headers["x-api-key"] || headers.authorization) return;
    const key = process.env.AGENTSHIELD_API_KEY;
    if (typeof key === "string" && key.trim()) {
      proxyReq.setHeader("X-API-Key", key.trim());
    }
  });
}
