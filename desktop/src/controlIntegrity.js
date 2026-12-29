import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

export const CONTROL_SECRET_BASENAME = "control_secret";
export const MAX_PAUSE_DURATION_MS = 60 * 60 * 1000;

export function controlSecretPath(userData) {
  return path.join(userData, CONTROL_SECRET_BASENAME);
}

export function ensureControlSecret(userData) {
  const file = controlSecretPath(userData);
  if (fs.existsSync(file)) {
    try {
      const parsed = JSON.parse(fs.readFileSync(file, "utf8"));
      const secret = String(parsed?.secret || "").trim();
      if (secret) return secret;
    } catch {
      const legacy = fs.readFileSync(file, "utf8").trim();
      if (legacy) return legacy;
    }
  }
  const secret = crypto.randomBytes(32).toString("hex");
  fs.mkdirSync(userData, { recursive: true });
  fs.writeFileSync(
    file,
    `${JSON.stringify({ secret, createdAt: new Date().toISOString() }, null, 2)}\n`,
    { encoding: "utf8", mode: 0o600 },
  );
  return secret;
}

function canonicalJson(value) {
  return JSON.stringify(sortDeep(value));
}

function sortDeep(value) {
  if (Array.isArray(value)) return value.map(sortDeep);
  if (value && typeof value === "object") {
    const keys = Object.keys(value).sort();
    const out = {};
    for (const key of keys) out[key] = sortDeep(value[key]);
    return out;
  }
  return value;
}

export function signPayload(payload, secret) {
  return crypto.createHmac("sha256", String(secret)).update(canonicalJson(payload)).digest("hex");
}

export function buildSignedEnvelope(payload, secret) {
  const body = { ...payload };
  return {
    version: 1,
    payload: body,
    mac: signPayload(body, secret),
  };
}

export function writeSignedJsonFile(filePath, payload, secret) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const envelope = buildSignedEnvelope(payload, secret);
  fs.writeFileSync(filePath, `${JSON.stringify(envelope, null, 2)}\n`, "utf8");
  return envelope;
}

export function approvedDirsSnapshotPath(userData) {
  return path.join(userData, "approved_dirs.snapshot.json");
}

export function writeApprovedDirsSnapshot(userData, approvedDirs, secret) {
  const payload = {
    approvedDirs: approvedDirs.map((entry) => path.resolve(String(entry))),
    updated_at: new Date().toISOString(),
  };
  return writeSignedJsonFile(approvedDirsSnapshotPath(userData), payload, secret);
}

export function appendPauseAuditLine(auditLogPath, { decision, note }) {
  if (!auditLogPath) return;
  const timestamp = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const label = String(note || "pause-control")
    .replace(/[\t\r\n]/g, " ")
    .slice(0, 120);
  const line = `${timestamp}\tprotection_pause\tsystem\t${label}\t${String(decision)}\t\n`;
  fs.mkdirSync(path.dirname(auditLogPath), { recursive: true });
  fs.appendFileSync(auditLogPath, line, "utf8");
}