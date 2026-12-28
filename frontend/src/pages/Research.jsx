import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import {
  HELDOUT_METRICS,
  VALIDATION_METRICS,
  categoriesIn,
  chartCeiling,
  filterByCategory,
  filterByDetector,
  formatMetric,
  seriesFromRows,
  seriesFromValidation,
} from "../domain/charts.js";
import { asText } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { BarChart } from "../components/BarChart.jsx";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";

export function Research({ embedded = false }) {
  const version = useSessionVersion();
  const state = useAsync(() => api.comparison(), [version]);
  const data = state.data;
  const Heading = embedded ? "h2" : "h1";

  return (
    <>
      <Heading>Research comparison</Heading>
      <p className="lede">Charts from saved experiment files. They do not re-check your documents.</p>
      {state.loading ? <p role="status">Loading research comparison…</p> : null}
      <ErrorNote error={state.error} />
      {data ? (
        <>
          <Disclaimer text={asText(data.disclaimer)} />
          <WarningList warnings={data.warnings} />
          <HeldoutSection heldout={data.heldout} />
          <ValidationSection validation={data.validation} />
        </>
      ) : null}
    </>
  );
}

function WarningList({ warnings }) {
  const items = Array.isArray(warnings) ? warnings.filter((item) => typeof item === "string") : [];
  if (items.length === 0) return null;
  return (
    <div className="banner" role="status">
      {items.map((warning) => (
        <p key={warning}>{warning}</p>
      ))}
    </div>
  );
}

function HeldoutSection({ heldout }) {
  const [metricId, setMetricId] = useState("f1");
  const [category, setCategory] = useState("");
  const [detectorQuery, setDetectorQuery] = useState("");
  const metric = HELDOUT_METRICS.find((item) => item.id === metricId) || HELDOUT_METRICS[0];
  const overall = filterByDetector(heldout?.overall, detectorQuery);
  const categories = categoriesIn(heldout?.by_category);
  const categoryRows = filterByDetector(filterByCategory(heldout?.by_category, category), detectorQuery);
  const overallSeries = seriesFromRows(overall, metric.id);
  const categorySeries = seriesFromRows(categoryRows, metric.id);

  useEffect(() => {
    if (!category && categories.length > 0) setCategory(categories[0]);
  }, [category, categories]);

  if (!heldout) {
    return (
      <section className="panel">
        <h2>Held-out comparison</h2>
        <p>The API does not have a held-out comparison file yet.</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <h2>Held-out comparison</h2>
      <div className="filters">
        <label>
          Chart metric
          <select value={metric.id} onChange={(event) => setMetricId(event.target.value)}>
            {HELDOUT_METRICS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Category
          <select value={category} onChange={(event) => setCategory(event.target.value)}>
            {categories.length === 0 ? <option value="">No categories</option> : null}
            {categories.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label className="span-2">
          Detector filter
          <input value={detectorQuery} onChange={(event) => setDetectorQuery(event.target.value)} placeholder="Filter detector name" />
        </label>
      </div>
      <BarChart
        title={`Held-out ${metric.label} by detector`}
        series={overallSeries}
        ceiling={chartCeiling(overallSeries, metric.unit)}
        unit={metric.unit}
      />
      <MetricTable rows={overall} metrics={HELDOUT_METRICS} caption="Held-out overall metrics" />
      <BarChart
        title={category ? `Held-out ${metric.label} for ${category}` : `Held-out ${metric.label} by category`}
        series={categorySeries}
        ceiling={chartCeiling(categorySeries, metric.unit)}
        unit={metric.unit}
      />
      <MetricTable rows={categoryRows} metrics={HELDOUT_METRICS} caption="Held-out metrics for the selected category" />
    </section>
  );
}

function ValidationSection({ validation }) {
  const [metricId, setMetricId] = useState("f1");
  const [detectorQuery, setDetectorQuery] = useState("");
  const metric = VALIDATION_METRICS.find((item) => item.id === metricId) || VALIDATION_METRICS[0];
  if (!validation) {
    return (
      <section className="panel">
        <h2>Validation metrics</h2>
        <p>The API does not have a validation metrics file yet.</p>
      </section>
    );
  }
  const models = filterModels(validation.models, detectorQuery);
  const series = seriesFromValidation({ models }, metric.id);
  return (
    <section className="panel">
      <h2>Validation metrics</h2>
      <p className="muted">{asText(validation.note)}</p>
      <p className="muted">
        Train rows: {asText(validation.train_rows) || "—"} · Validation rows: {asText(validation.val_rows) || "—"}
      </p>
      <div className="filters">
        <label>
          Chart metric
          <select value={metric.id} onChange={(event) => setMetricId(event.target.value)}>
            {VALIDATION_METRICS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label className="span-2">
          Detector filter
          <input value={detectorQuery} onChange={(event) => setDetectorQuery(event.target.value)} placeholder="Filter model name" />
        </label>
      </div>
      <BarChart
        title={`Validation ${metric.label} by model`}
        series={series}
        ceiling={chartCeiling(series, metric.unit)}
        unit={metric.unit}
      />
      <ValidationTable models={models} />
    </section>
  );
}

function filterModels(models, query) {
  if (!models || typeof models !== "object") return {};
  const needle = query.trim().toLowerCase();
  const next = {};
  for (const [name, model] of Object.entries(models)) {
    if (!needle || name.toLowerCase().includes(needle)) next[name] = model;
  }
  return next;
}

function MetricTable({ rows, metrics, caption }) {
  const list = Array.isArray(rows) ? rows : [];
  return (
    <div className="table-wrap">
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th>Detector</th>
            <th>Category</th>
            {metrics.map((metric) => (
              <th key={metric.id}>{metric.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {list.length === 0 ? (
            <tr>
              <td colSpan={2 + metrics.length}>No rows for this filter.</td>
            </tr>
          ) : (
            list.map((row, index) => (
              <tr key={`${row.detector}-${row.category}-${index}`}>
                <td>{asText(row.detector)}</td>
                <td>{asText(row.category) || "—"}</td>
                {metrics.map((metric) => (
                  <td key={metric.id}>{formatMetric(row[metric.id], metric.unit)}</td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

function ValidationTable({ models }) {
  const entries = Object.entries(models || {});
  return (
    <div className="table-wrap">
      <table>
        <caption>Validation metrics by model</caption>
        <thead>
          <tr>
            <th>Model</th>
            {VALIDATION_METRICS.map((metric) => (
              <th key={metric.id}>{metric.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {entries.length === 0 ? (
            <tr>
              <td colSpan={1 + VALIDATION_METRICS.length}>No models for this filter.</td>
            </tr>
          ) : (
            entries.map(([name, model]) => {
              const metrics = model && model.val_metrics ? model.val_metrics : {};
              return (
                <tr key={name}>
                  <td>{name}</td>
                  {VALIDATION_METRICS.map((metric) => (
                    <td key={metric.id}>{formatMetric(metrics[metric.id], metric.unit)}</td>
                  ))}
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}
