import fs from "node:fs";
import path from "node:path";
import {
  MAX_PAUSE_DURATION_MS,
  appendPauseAuditLine,
  ensureControlSecret,
  signPayload,
  writeSignedJsonFile,
} from "./controlIntegrity.js";

export function protectionPauseFilePath(userData) {
  return path.join(userData, "protection_pause.json");
}

/** @returns {{ paused: boolean, until: number | null, note?: string, verifyError?: string }} */
export function readProtectionPauseFile(userData) {
  const file = protectionPauseFilePath(userData);
  if (!fs.existsSync(file)) return { paused: false, until: null };
  const secret = ensureControlSecret(userData);
  try {
    const raw = JSON.parse(fs.readFileSync(file, "utf8"));
    const payload = raw?.payload;
    const mac = raw?.mac;
    if (!payload || typeof payload !== "object" || typeof mac !== "string") {
      return { paused: false, until: null, verifyError: "unsigned" };
    }
    if (signPayload(payload, secret) !== mac) {
      return { paused: false, until: null, verifyError: "bad signature" };
    }
    return validatePausePayload(payload, userData);
  } catch {
    return { paused: false, until: null, verifyError: "unreadable" };
  }
}

function validatePausePayload(payload, userData) {
  const now = Date.now();
  const paused = Boolean(payload.paused);
  if (!paused) return { paused: false, until: null };

  const until = Number(payload.until);
  if (!Number.isFinite(until)) {
    return { paused: false, until: null, verifyError: "missing expiry" };
  }
  if (until <= now) {
    writeProtectionPauseFile(userData, { paused: false, until: null, note: "expired" });
    return { paused: false, until: null, note: "expired" };
  }
  if (until > now + MAX_PAUSE_DURATION_MS + 5000) {
    return { paused: false, until: null, verifyError: "expiry too far" };
  }
  const started = payload.started_at_ms == null ? null : Number(payload.started_at_ms);
  if (started != null && Number.isFinite(started)) {
    if (started > now + 60_000) return { paused: false, until: null, verifyError: "future start" };
    if (until - started > MAX_PAUSE_DURATION_MS + 5000) {
      return { paused: false, until: null, verifyError: "too long" };
    }
  }
  return {
    paused: true,
    until,
    note: payload.note ? String(payload.note) : "",
  };
}

export function writeProtectionPauseFile(userData, { paused, until = null, note = "", auditLogPath = null }) {
  const secret = ensureControlSecret(userData);
  const now = Date.now();
  const body = {
    paused: Boolean(paused),
    until: until === null || until === undefined ? null : Number(until),
    note: String(note || ""),
    started_at_ms: Boolean(paused) ? now : null,
    updated_at: new Date().toISOString(),
  };
  if (body.paused) {
    if (body.until === null || Number.isNaN(body.until)) {
      throw new Error("Signed pause requires a fixed expiry time.");
    }
    if (body.until - now > MAX_PAUSE_DURATION_MS) {
      throw new Error("Pause length exceeds the maximum allowed.");
    }
  } else {
    body.until = null;
    body.started_at_ms = null;
  }
  writeSignedJsonFile(protectionPauseFilePath(userData), body, secret);
  if (auditLogPath) {
    appendPauseAuditLine(auditLogPath, {
      decision: body.paused ? "paused" : "resumed",
      note: body.note,
    });
  }
  return body;
}

export const PAUSE_PRESETS = {
  "15m": 15 * 60 * 1000,
  "1h": 60 * 60 * 1000,
};

export function pauseUntilForPreset(preset) {
  const delta = PAUSE_PRESETS[preset];
  if (delta === undefined || delta === null) return null;
  return Date.now() + delta;
}

export function protectionPauseSummary(state) {
  if (!state?.paused) {
    return { paused: false, label: "Protection on", caption: "Checkpoint is enforcing scans" };
  }
  if (state.until) {
    const mins = Math.max(1, Math.ceil((state.until - Date.now()) / 60_000));
    return {
      paused: true,
      label: "Protection paused",
      caption: mins === 1 ? "Resumes in about 1 minute" : `Resumes in about ${mins} minutes`,
    };
  }
  return {
    paused: true,
    label: "Protection paused",
    caption: "Until you turn protection back on",
  };
}