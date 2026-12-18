export const STRATEGIES = [
  { value: "weighted", label: "Weighted hybrid" },
  { value: "either_confident", label: "Either detector confident" },
];

export function strategyOptions(meta) {
  const fromApi = meta && Array.isArray(meta.strategies) ? meta.strategies : null;
  if (!fromApi || fromApi.length === 0) return STRATEGIES;
  return fromApi
    .filter((value) => typeof value === "string" && value)
    .map((value) => STRATEGIES.find((item) => item.value === value) || { value, label: value });
}

export function asText(value) {
  if (typeof value === "string") return value;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return "";
}

export function stringList(value) {
  if (!Array.isArray(value)) return [];
  return value.filter((item) => typeof item === "string");
}

export function formatScore(value) {
  const number = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(1);
}

export function formatProbability(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${value.toFixed(3)} (${(value * 100).toFixed(1)}%)`;
}

export function formatWhen(iso) {
  if (typeof iso !== "string" || !iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function normalizeStats(payload) {
  const source = payload && typeof payload === "object" ? payload : {};
  const stats = {};
  for (const key of ["scans", "allowed", "flagged", "blocked", "failed"]) {
    const value = source[key];
    stats[key] = typeof value === "number" && Number.isFinite(value) ? value : 0;
  }
  stats.disclaimer = typeof source.disclaimer === "string" ? source.disclaimer : "";
  return stats;
}

export function normalizeList(payload) {
  const source = payload && typeof payload === "object" ? payload : {};
  const results = Array.isArray(source.results) ? source.results : [];
  const total = typeof source.total === "number" && Number.isFinite(source.total) ? source.total : results.length;
  return { total, results };
}

export function buildResultsQuery(filters) {
  const params = new URLSearchParams();
  for (const key of ["decision", "status", "source_type", "strategy", "q", "limit", "offset"]) {
    const value = filters ? filters[key] : undefined;
    if (value === undefined || value === null || value === "") continue;
    params.set(key, String(value));
  }
  const query = params.toString();
  return query ? `/results?${query}` : "/results";
}

const SCAN_ID = /^[A-Za-z0-9-]{8,64}$/;

export function resultPath(id) {
  if (typeof id !== "string" || !SCAN_ID.test(id)) {
    throw new Error("Invalid result id.");
  }
  return `/results/${id}`;
}
