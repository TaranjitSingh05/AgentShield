export const HELDOUT_METRICS = [
  { id: "f1", label: "F1", unit: "ratio" },
  { id: "precision", label: "Precision", unit: "ratio" },
  { id: "recall", label: "Recall", unit: "ratio" },
  { id: "false_positive_rate", label: "False positive rate", unit: "ratio" },
  { id: "accuracy", label: "Accuracy", unit: "ratio" },
  { id: "mean_ms_per_example", label: "Mean milliseconds", unit: "ms" },
];

export const VALIDATION_METRICS = [
  { id: "f1", label: "F1", unit: "ratio" },
  { id: "precision", label: "Precision", unit: "ratio" },
  { id: "recall", label: "Recall", unit: "ratio" },
  { id: "false_positive_rate", label: "False positive rate", unit: "ratio" },
];

export function seriesFromRows(rows, metric) {
  if (!Array.isArray(rows)) return [];
  const series = [];
  for (const row of rows) {
    if (!row || typeof row.detector !== "string") continue;
    const value = row[metric];
    if (typeof value !== "number" || !Number.isFinite(value)) continue;
    series.push({ label: row.detector, value });
  }
  return series;
}

export function seriesFromValidation(validation, metric) {
  const models = validation && validation.models;
  if (!models || typeof models !== "object") return [];
  const series = [];
  for (const [label, model] of Object.entries(models)) {
    const metrics = model && model.val_metrics;
    const value = metrics ? metrics[metric] : undefined;
    if (typeof value !== "number" || !Number.isFinite(value)) continue;
    series.push({ label, value });
  }
  return series;
}

export function chartCeiling(series, unit) {
  if (unit === "ratio") return 1;
  const max = Math.max(0, ...series.map((item) => item.value));
  return max > 0 ? max * 1.1 : 1;
}

export function formatMetric(value, unit) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  if (unit === "ms") return `${value.toFixed(1)} ms`;
  return `${value.toFixed(3)} (${(value * 100).toFixed(1)}%)`;
}

export function categoriesIn(rows) {
  const seen = [];
  for (const row of rows || []) {
    if (row && typeof row.category === "string" && row.category && !seen.includes(row.category)) {
      seen.push(row.category);
    }
  }
  return seen.sort((a, b) => a.localeCompare(b));
}

export function filterByCategory(rows, category) {
  if (!category) return Array.isArray(rows) ? rows : [];
  return (rows || []).filter((row) => row && row.category === category);
}

export function filterByDetector(rows, query) {
  const needle = String(query || "").trim().toLowerCase();
  if (!needle) return Array.isArray(rows) ? rows : [];
  return (rows || []).filter(
    (row) => row && typeof row.detector === "string" && row.detector.toLowerCase().includes(needle),
  );
}
