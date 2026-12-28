import { decisionLabel, decisionTone, severityLabel, severityTone, statusLabel, statusTone } from "../domain/labels.js";

export function Badge({ tone = "medium", children }) {
  return (
    <span className="badge" data-tone={tone}>
      {children}
    </span>
  );
}

export function DecisionBadge({ decision }) {
  return (
    <span className="badge" data-tone={decisionTone(decision)}>
      {decisionLabel(decision)}
    </span>
  );
}

export function StatusBadge({ status }) {
  return (
    <span className="badge" data-tone={statusTone(status)}>
      {statusLabel(status)}
    </span>
  );
}

export function SeverityBadge({ severity }) {
  return (
    <span className="badge" data-tone={severityTone(severity)}>
      Severity: {severityLabel(severity)}
    </span>
  );
}
