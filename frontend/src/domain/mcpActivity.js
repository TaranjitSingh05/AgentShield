const SOURCE_HEADING = {
  file: "File",
  web: "Web page",
  tool_output: "Tool output",
  text: "Text",
  email: "Email",
  listing: "Folder listing",
};

export function mcpSourceHeading(sourceType) {
  const key = String(sourceType || "").trim().toLowerCase();
  return SOURCE_HEADING[key] || "AI tool check";
}

export function mcpActivitySummary(row) {
  if (!row) return "AI tool check";
  const heading = mcpSourceHeading(row.sourceType);
  const label = row.sourceLabel && row.sourceLabel !== "-" ? row.sourceLabel : heading;
  const decision = String(row.decision || "").toLowerCase();
  if (decision === "allow" || decision === "ok") {
    return `${heading}: ${label} — allowed through the MCP guard.`;
  }
  if (decision === "block") {
    return `${heading}: ${label} — blocked by the MCP guard.`;
  }
  if (decision === "flag") {
    return `${heading}: ${label} — flagged by the MCP guard.`;
  }
  if (decision === "failed") {
    return `${heading}: ${label} — check failed (treat as unsafe).`;
  }
  if (decision === "refused") {
    return `${heading}: ${label} — refused by policy.`;
  }
  return `${heading}: ${label}`;
}