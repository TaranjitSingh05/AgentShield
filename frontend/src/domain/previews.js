const previews = new Map();
let lastId = "";

export const SCANS_EVENT = "agentshield-scans";

export function rememberScan(id, text) {
  if (typeof id !== "string" || !id) return;
  lastId = id;
  if (typeof text === "string") previews.set(id, text);
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(SCANS_EVENT));
  }
}

export function previewFor(id) {
  const value = previews.get(id);
  return typeof value === "string" ? value : "";
}

export function lastScanId() {
  return lastId;
}

export function clearPreviews() {
  previews.clear();
  lastId = "";
}
