const SOURCE_HEADING = {
  file: "File",
  web: "Web page",
  tool_output: "Tool output",
  text: "Text",
  email: "Email",
  listing: "Folder listing",
  send_email: "Action: email",
  upload_or_post_data: "Action: upload",
  run_command: "Action: command",
  delete_or_modify_files: "Action: files",
  install_software: "Action: install",
  make_payment: "Action: payment",
  share_credentials: "Action: credentials",
  other: "Action: other",
};

export function mcpSourceHeading(sourceType) {
  const key = String(sourceType || "").trim().toLowerCase();
  return SOURCE_HEADING[key] || "AI tool check";
}

export function mcpActivitySummary(row) {
  if (!row) return "AI tool check";
  const tool = String(row.tool || "").toLowerCase();
  const heading =
    tool === "check_action"
      ? mcpSourceHeading(row.sourceType)
      : mcpSourceHeading(row.sourceType);
  const label = row.sourceLabel && row.sourceLabel !== "-" ? row.sourceLabel : heading;
  const decision = String(row.decision || "").toLowerCase();
  if (tool === "check_action") {
    if (decision === "allow") return `Action guard: ${label} — allowed.`;
    if (decision === "deny") return `Action guard: ${label} — denied.`;
    if (decision === "pending") return `Action guard: ${label} — waiting for approval.`;
    if (decision === "refused") return `Action guard: ${label} — refused.`;
    return `Action guard: ${label}`;
  }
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