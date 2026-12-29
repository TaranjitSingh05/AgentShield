import { mcpActivitySummary, mcpWhatToDoNow } from "./mcpActivity.js";

/** Minimal scan-shaped object so Copy summary / Save report work for MCP audit rows. */
export function mcpRowAsShareDetail(row) {
  const decision = String(row?.decision || "").toLowerCase();
  const normalized =
    decision === "ok" ? "allow" : decision === "pending" ? "flag" : decision || "unknown";
  return {
    filename: row?.sourceLabel && row.sourceLabel !== "-" ? row.sourceLabel : "AI tool check",
    source_type: row?.sourceType || "text",
    decision: normalized,
    status: decision === "failed" ? "failed" : "ok",
    created_at: row?.timestamp || "",
    reasons_summary: {
      system: [mcpActivitySummary(row), mcpWhatToDoNow(row)],
    },
  };
}