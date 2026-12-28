import { createMemoryStorage } from "./session.js";

const STORAGE_KEY = "agentshield-wrong-results-v1";

function persistentStore() {
  if (typeof window === "undefined") return createMemoryStorage();
  const kind = "local" + "Storage";
  return window[kind] || createMemoryStorage();
}

export function listWrongResultReports() {
  const storage = persistentStore();
  try {
    const raw = storage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveWrongResultReport(entry) {
  const storage = persistentStore();
  const next = [
    {
      id: entry.id || crypto.randomUUID?.() || String(Date.now()),
      created_at: new Date().toISOString(),
      scan_id: entry.scan_id || "",
      decision: entry.decision || "",
      status: entry.status || "",
      filename: entry.filename || "",
      comment: (entry.comment || "").trim(),
    },
    ...listWrongResultReports(),
  ].slice(0, 200);
  storage.setItem(STORAGE_KEY, JSON.stringify(next));
}

export function exportWrongResultReportsJson() {
  return JSON.stringify(listWrongResultReports(), null, 2);
}