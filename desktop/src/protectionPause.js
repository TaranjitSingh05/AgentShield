import fs from "node:fs";
import path from "node:path";

export function protectionPauseFilePath(userData) {
  return path.join(userData, "protection_pause.json");
}

/** @returns {{ paused: boolean, until: number | null, note?: string }} */
export function readProtectionPauseFile(userData) {
  const file = protectionPauseFilePath(userData);
  if (!fs.existsSync(file)) return { paused: false, until: null };
  try {
    const raw = JSON.parse(fs.readFileSync(file, "utf8"));
    const paused = Boolean(raw.paused);
    let until = raw.until;
    if (until === null || until === undefined || until === "") until = null;
    else until = Number(until);
    if (Number.isNaN(until)) until = null;
    const now = Date.now();
    if (paused && until !== null && until <= now) {
      writeProtectionPauseFile(userData, { paused: false, until: null });
      return { paused: false, until: null, note: "expired" };
    }
    return { paused, until, note: raw.note ? String(raw.note) : "" };
  } catch {
    return { paused: false, until: null };
  }
}

export function writeProtectionPauseFile(userData, { paused, until = null, note = "" }) {
  fs.mkdirSync(userData, { recursive: true });
  const payload = {
    paused: Boolean(paused),
    until: until === null || until === undefined ? null : Number(until),
    note: String(note || ""),
    updated_at: new Date().toISOString(),
  };
  fs.writeFileSync(protectionPauseFilePath(userData), JSON.stringify(payload, null, 2), "utf8");
  return payload;
}

export const PAUSE_PRESETS = {
  "15m": 15 * 60 * 1000,
  "1h": 60 * 60 * 1000,
  manual: null,
};

export function pauseUntilForPreset(preset) {
  const delta = PAUSE_PRESETS[preset];
  if (delta === undefined) return null;
  if (delta === null) return null;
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