import { formatMetric } from "../domain/charts.js";

export function BarChart({ title, series, ceiling, unit }) {
  const max = ceiling > 0 ? ceiling : 1;
  return (
    <figure className="chart">
      <figcaption>{title}</figcaption>
      {series.length === 0 ? (
        <p className="muted">No points for this chart.</p>
      ) : (
        <div className="chart-rows" role="list">
          {series.map((item) => {
            const width = Math.max(0, Math.min(100, (item.value / max) * 100));
            return (
              <div className="chart-row" role="listitem" key={item.label}>
                <span className="chart-label">{item.label}</span>
                <span className="chart-track" aria-hidden="true">
                  <span className="chart-bar" style={{ width: `${width}%` }} />
                </span>
                <span className="chart-value">{formatMetric(item.value, unit)}</span>
              </div>
            );
          })}
        </div>
      )}
    </figure>
  );
}
