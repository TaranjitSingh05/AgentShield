import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

const CREDENTIALS_FILE = "credentials.json";

export function credentialsPath(userData) {
  return path.join(userData, CREDENTIALS_FILE);
}

export function readStoredApiKey(userData) {
  const file = credentialsPath(userData);
  if (!fs.existsSync(file)) return "";
  try {
    const parsed = JSON.parse(fs.readFileSync(file, "utf8"));
    return typeof parsed.apiKey === "string" ? parsed.apiKey.trim() : "";
  } catch {
    return "";
  }
}

export function ensureApiKey(userData) {
  const existing = readStoredApiKey(userData);
  if (existing) return existing;
  const apiKey = crypto.randomBytes(32).toString("hex");
  fs.mkdirSync(userData, { recursive: true });
  const file = credentialsPath(userData);
  const payload = JSON.stringify({ apiKey, createdAt: new Date().toISOString() }, null, 2);
  fs.writeFileSync(file, payload, { encoding: "utf8", mode: 0o600 });
  return apiKey;
}