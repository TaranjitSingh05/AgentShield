import { DecisionBadge, StatusBadge } from "./Badge.jsx";
import { strategyLabel } from "../domain/labels.js";
import { asText, formatScore, formatWhen } from "../domain/view.js";

export function ScanTable({ rows }) {
  if (!rows.length) return <p className="muted">No scans in this list.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>When</th>
            <th>Source</th>
            <th>Name</th>
            <th>Decision</th>
            <th>Status</th>
            <th>Risk score</th>
            <th>Strategy</th>
            <th>Report</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const id = asText(row.id);
            return (
              <tr key={id || JSON.stringify(row.created_at)}>
                <td>{formatWhen(row.created_at)}</td>
                <td>
                  {row.source_type === "file"
                    ? "File"
                    : row.source_type === "text"
                      ? "Text"
                      : row.source_type === "watcher"
                        ? "Watcher"
                        : asText(row.source_type)}
                </td>
                <td>{asText(row.filename) || (row.source_type === "text" ? "Pasted text" : "—")}</td>
                <td>
                  <DecisionBadge decision={row.decision} />
                </td>
                <td>
                  <StatusBadge status={row.status} />
                </td>
                <td>{formatScore(row.risk_score)}</td>
                <td>{strategyLabel(row.strategy)}</td>
                <td>
                  {id ? <a href={`#/report/${encodeURIComponent(id)}`}>View report</a> : "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
