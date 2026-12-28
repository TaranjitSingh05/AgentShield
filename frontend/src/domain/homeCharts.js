import { matchCategories } from "./explain.js";
import { asText } from "./view.js";

export const CATEGORY_PLAIN = {
  "instruction override": "Told the AI to ignore its rules",
  "system prompt extraction": "Tried to reveal hidden instructions",
  "role manipulation": "Tried to make the AI pretend",
  "safety bypass": "Tried to get around safety rules",
  "data exfiltration": "Tried to send data elsewhere",
  "hidden or embedded instructions": "Hid instructions in the document",
};

export function plainCategory(category) {
  const key = asText(category).trim().toLowerCase();
  if (CATEGORY_PLAIN[key]) return CATEGORY_PLAIN[key];
  if (key) return key.charAt(0).toUpperCase() + key.slice(1);
  return "Looked like instructions for an AI";
}

export function outcomeMix(stats) {
  const source = stats && typeof stats === "object" ? stats : {};
  return [
    { key: "allow", label: "Allowed", value: numberOrZero(source.allowed) },
    { key: "flag", label: "Needs review", value: numberOrZero(source.flagged) },
    { key: "block", label: "Blocked", value: numberOrZero(source.blocked) },
  ];
}

export function scansByDay(rows, days = 7, now = new Date()) {
  const count = Math.max(1, Math.min(14, Number(days) || 7));
  const end = startOfDay(now);
  const buckets = [];
  for (let offset = count - 1; offset >= 0; offset -= 1) {
    const day = new Date(end);
    day.setDate(end.getDate() - offset);
    buckets.push({
      key: dayKey(day),
      label: weekdayLabel(day),
      value: 0,
    });
  }
  const index = new Map(buckets.map((item, position) => [item.key, position]));
  for (const row of Array.isArray(rows) ? rows : []) {
    const created = parseDate(row && row.created_at);
    if (!created) continue;
    const key = dayKey(created);
    const position = index.get(key);
    if (position === undefined) continue;
    buckets[position].value += 1;
  }
  return buckets;
}

export function threatTypeCounts(details, limit = 4) {
  const counts = new Map();
  for (const detail of Array.isArray(details) ? details : []) {
    const seen = new Set();
    for (const category of matchCategories(detail)) {
      const key = category.trim().toLowerCase();
      if (!key || seen.has(key)) continue;
      seen.add(key);
      counts.set(key, (counts.get(key) || 0) + 1);
    }
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, Math.max(1, limit))
    .map(([key, value]) => ({
      key,
      label: plainCategory(key),
      value,
    }));
}

export function sparkCeiling(series) {
  const max = Math.max(0, ...(Array.isArray(series) ? series.map((item) => numberOrZero(item && item.value)) : []));
  return max > 0 ? max : 1;
}

function numberOrZero(value) {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : 0;
}

function parseDate(value) {
  if (typeof value !== "string" || !value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function startOfDay(value) {
  const date = value instanceof Date ? new Date(value) : new Date();
  date.setHours(0, 0, 0, 0);
  return date;
}

function dayKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function weekdayLabel(date) {
  return new Intl.DateTimeFormat(undefined, { weekday: "short" }).format(date);
}
