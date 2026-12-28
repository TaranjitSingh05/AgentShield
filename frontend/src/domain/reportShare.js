import {
  activityLine,
  decisionHeading,
  displayName,
  evidenceQuotes,
  recommendation,
  whatHappened,
  whySentences,
} from "./explain.js";
import { asText, formatWhen } from "./view.js";

export function copySummaryText(detail, preview) {
  const rec = recommendation(detail && detail.decision, detail && detail.status);
  const why = whySentences(detail);
  const evidence = evidenceQuotes(detail);
  const lines = [
    `AgentShield — ${decisionHeading(detail && detail.decision, detail && detail.status)}`,
    "",
    `Document: ${displayName(detail)}`,
    formatWhen(detail && detail.created_at) ? `When: ${formatWhen(detail.created_at)}` : "",
    "",
    "What happened",
    whatHappened(detail),
    "",
    "Why",
    ...why,
    "",
    "What to do now",
    rec.title,
    rec.body,
  ];
  if (evidence.length) {
    lines.push("", "What stood out");
    for (const item of evidence.slice(0, 6)) lines.push(`- ${item.text}`);
  }
  const previewText = typeof preview === "string" ? preview.trim() : "";
  if (previewText) {
    lines.push("", "Text from this session (not stored by AgentShield)", previewText.slice(0, 4000));
  }
  lines.push(
    "",
    "Detection is not guaranteed. Prompt injection is an adversarial problem. Failed or unclear checks must not be treated as safe.",
  );
  return lines.filter((line, index) => line !== "" || lines[index - 1] !== "").join("\n").trim() + "\n";
}

export function htmlReport(detail, preview) {
  const rec = recommendation(detail && detail.decision, detail && detail.status);
  const why = whySentences(detail);
  const evidence = evidenceQuotes(detail);
  const title = escapeHtml(`${decisionHeading(detail && detail.decision, detail && detail.status)} — ${displayName(detail)}`);
  const whyHtml = why.map((line) => `<p>${escapeHtml(line)}</p>`).join("");
  const evidenceHtml = evidence
    .slice(0, 8)
    .map((item) => `<blockquote>${escapeHtml(item.text)}</blockquote>`)
    .join("");
  const previewHtml = typeof preview === "string" && preview.trim()
    ? `<h2>Text from this session</h2><pre>${escapeHtml(preview.slice(0, 8000))}</pre>`
    : "";
  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>${title}</title>
  <style>
    body { font: 18px/1.55 "Segoe UI", sans-serif; color: #1c1814; background: #f4efe6; margin: 0; padding: 32px; }
    main { max-width: 42rem; }
    h1 { font-size: 1.8rem; }
    .rec { background: #fffaf2; border: 1px solid #d4cbba; border-radius: 10px; padding: 16px; }
    blockquote, pre { background: #e8e1d4; border-radius: 10px; padding: 12px 14px; white-space: pre-wrap; }
    .muted { color: #5a5248; }
  </style>
</head>
<body>
  <main>
    <p class="muted">AgentShield report</p>
    <h1>${title}</h1>
    <p>${escapeHtml(whatHappened(detail))}</p>
    <h2>Why</h2>
    ${whyHtml}
    <h2>What to do now</h2>
    <div class="rec">
      <p><strong>${escapeHtml(rec.title)}</strong></p>
      <p>${escapeHtml(rec.body)}</p>
    </div>
    ${evidenceHtml ? `<h2>What stood out</h2>${evidenceHtml}` : ""}
    ${previewHtml}
    <p class="muted">Detection is not guaranteed. Prompt injection is an adversarial problem. Failed or unclear checks must not be treated as safe.</p>
  </main>
</body>
</html>
`;
}

export function reportFilename(detail, extension) {
  const base = displayName(detail)
    .replace(/[^\w.-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48) || "document";
  return `agentshield-${base}.${extension}`;
}

export async function copyText(text) {
  if (typeof navigator === "undefined" || !navigator.clipboard || !navigator.clipboard.writeText) {
    throw new Error("Copy is not available in this window.");
  }
  await navigator.clipboard.writeText(text);
}

export function downloadText(filename, content, mime) {
  if (typeof document === "undefined") return;
  const blob = new Blob([content], { type: mime || "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function activitySummary(row, detail) {
  return copySummaryText(detail && detail.id ? detail : { ...row, ...(detail || {}) }, "");
}

export function escapeHtml(value) {
  return asText(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export { activityLine };
