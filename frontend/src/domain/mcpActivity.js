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
  if (tool === "protection_pause") {
    const decision = String(row.decision || "").toLowerCase();
    if (decision === "paused") return "Protection paused — blocking is off; scans continue.";
    if (decision === "resumed") return "Protection resumed — blocking is on again.";
    return "Protection pause updated.";
  }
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
  if (decision === "paused_allow") {
    return `${heading}: ${label} — allowed while protection is paused (scan still ran).`;
  }
  if (decision === "allow" || decision === "ok") {
    return `${heading}: ${label} — allowed through the MCP guard.`;
  }
  if (decision === "paused" || decision === "resumed") {
    return `${heading}: ${label}.`;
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

export function mcpWhatToDoNow(row) {
  const decision = String(row?.decision || "").toLowerCase();
  const tool = String(row?.tool || "").toLowerCase();
  if (tool === "check_action") {
    if (decision === "pending") return "Open Approvals and choose Allow once, Deny, or Always deny.";
    if (decision === "deny" || decision === "refused") return "Do not run this step until you have reviewed the session.";
    return "No action needed for this guard step.";
  }
  if (decision === "block" || decision === "refused") {
    return "Do not let your assistant use this content until a person you trust has reviewed it.";
  }
  if (decision === "flag") {
    return "Read the flagged item yourself before you let an assistant use it.";
  }
  if (decision === "failed") {
    return "Treat this as unsafe to send to an assistant until the check succeeds.";
  }
  if (decision === "paused_allow") {
    return "Protection is paused so content was not blocked, but the scan still ran. Turn protection back on when you can.";
  }
  if (decision === "allow" || decision === "ok") {
    return "Safe to use as far as AgentShield can tell. Detection is not guaranteed.";
  }
  return "Review this check before sending content to an assistant.";
}