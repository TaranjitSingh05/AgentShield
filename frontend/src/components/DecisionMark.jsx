import { decisionHeading } from "../domain/explain.js";
import { decisionTone } from "../domain/labels.js";

export function DecisionMark({ decision, status, size = "md" }) {
  const tone = status === "failed" ? "block" : decisionTone(decision);
  const shape = tone === "flag" ? "diamond" : tone === "block" ? "square" : "circle";
  const label = decisionHeading(decision, status);
  return (
    <span className={`decision-mark size-${size}`} data-tone={tone}>
      <span className={`mark-shape ${shape}`} aria-hidden="true" />
      <span className="mark-label">{label}</span>
    </span>
  );
}
