import { outcomeMix, sparkCeiling } from "../domain/homeCharts.js";
import { Icon } from "./Icon.jsx";

export function SparkChart({ series }) {
  const rows = Array.isArray(series) ? series : [];
  const ceiling = sparkCeiling(rows);
  const width = 280;
  const height = 100;
  const gap = 8;
  const barWidth = rows.length ? (width - gap * (rows.length - 1)) / rows.length : 0;
  return (
    <figure className="spark-chart">
      <figcaption className="visually-hidden">Documents checked on each of the last seven days</figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Checks over the last seven days">
        {rows.map((item, index) => {
          const h = Math.max(4, (item.value / ceiling) * 64);
          const x = index * (barWidth + gap);
          const y = 76 - h;
          return (
            <g key={item.key}>
              <rect className="spark-bar" x={x} y={y} width={barWidth} height={h} rx="4" />
              <text className="spark-count" x={x + barWidth / 2} y={y - 6} textAnchor="middle">
                {item.value}
              </text>
              <text className="spark-label" x={x + barWidth / 2} y="94" textAnchor="middle">
                {item.label}
              </text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

export function OutcomeDonut({ stats }) {
  const slices = outcomeMix(stats);
  const total = slices.reduce((sum, item) => sum + item.value, 0);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  return (
    <div className="donut-wrap">
      <svg className="donut" viewBox="0 0 120 120" role="img" aria-label="Allowed, needs review, and blocked checks">
        <circle className="donut-track" cx="60" cy="60" r={radius} />
        {total === 0 ? null : slices.map((item) => {
          const length = (item.value / total) * circumference;
          const circle = (
            <circle
              key={item.key}
              className={`donut-slice donut-${item.key}`}
              cx="60"
              cy="60"
              r={radius}
              strokeDasharray={`${length} ${circumference - length}`}
              strokeDashoffset={-offset}
            />
          );
          offset += length;
          return circle;
        })}
        <text className="donut-total" x="60" y="56" textAnchor="middle">
          {total}
        </text>
        <text className="donut-caption" x="60" y="72" textAnchor="middle">
          checks
        </text>
      </svg>
      <ul className="donut-legend">
        {slices.map((item) => (
          <li key={item.key}>
            <span className={`legend-mark legend-${item.key}`} aria-hidden="true" />
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ThreatList({ rows }) {
  const items = Array.isArray(rows) ? rows : [];
  if (items.length === 0) {
    return <p className="muted">No threat types recorded in recent checks.</p>;
  }
  const max = Math.max(...items.map((item) => item.value), 1);
  return (
    <ul className="threat-list">
      {items.map((item) => (
        <li key={item.key}>
          <span className="threat-icon">
            <Icon name="threat" size={16} />
          </span>
          <div>
            <p className="threat-label">{item.label}</p>
            <span className="threat-track" aria-hidden="true">
              <span className="threat-bar" style={{ width: `${(item.value / max) * 100}%` }} />
            </span>
          </div>
          <strong>{item.value}</strong>
        </li>
      ))}
    </ul>
  );
}
