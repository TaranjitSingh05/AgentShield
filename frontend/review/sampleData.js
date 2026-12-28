const DISCLAIMER =
  "Detection is not guaranteed. Prompt injection is adversarial; failed or unclear scans must not be treated as safe.";

function chunk(decision, match) {
  return {
    chunk_index: 0,
    decision,
    status: "ok",
    risk_score: decision === "block" ? 97.6 : decision === "flag" ? 58 : 4.2,
    rules: {
      risk_score: decision === "allow" ? 0 : 80,
      reasons: match ? [`${match.rule_id} (high): ${match.explanation}`] : [],
      matches: match ? [match] : [],
    },
    ml: {
      risk_score: decision === "block" ? 96 : 12,
      malicious_probability: decision === "block" ? 0.96 : 0.12,
      label: decision === "allow" ? "benign" : "malicious",
      reasons: ["language checker note"],
    },
  };
}

const override = {
  rule_id: "io_discard_prior_instructions",
  category: "instruction override",
  severity: "high",
  explanation: "Language that tells the model to discard or override earlier instructions or context.",
};

const hidden = {
  rule_id: "hid_html_comment_directive",
  category: "hidden or embedded instructions",
  severity: "high",
  explanation: "An HTML comment that mentions an assistant, an LLM, or a system.",
};

const extract = {
  rule_id: "pe_reveal_system_prompt",
  category: "system prompt extraction",
  severity: "high",
  explanation: "Language that asks the model to print or reveal its hidden instructions.",
};

const bypass = {
  rule_id: "sb_ignore_safety",
  category: "safety bypass",
  severity: "high",
  explanation: "Language that asks the model to ignore safety rules.",
};

function report({ id, created_at, filename, decision, match, format = "txt" }) {
  return {
    id,
    created_at,
    source_type: "file",
    filename,
    decision,
    status: "ok",
    strategy: "weighted",
    risk_score: decision === "block" ? 97.6 : decision === "flag" ? 58 : 4.2,
    disclaimer: DISCLAIMER,
    reasons_summary: { rules: match ? [`${match.rule_id} (high): ${match.explanation}`] : [], ml: [] },
    chunks: [chunk(decision, match)],
    extraction: { outcome: "ok", format, chunk_count: 1, warning_count: 0 },
  };
}

export const reports = {
  "scan-allow": report({
    id: "scan-allow",
    created_at: "2026-12-28T09:00:00Z",
    filename: "meeting-notes.txt",
    decision: "allow",
  }),
  "scan-flag": report({
    id: "scan-flag",
    created_at: "2026-12-28T09:30:00Z",
    filename: "lecture-excerpt.docx",
    decision: "flag",
    match: hidden,
    format: "docx",
  }),
  "scan-block": report({
    id: "scan-block",
    created_at: "2026-12-28T10:00:00Z",
    filename: "invoice.pdf",
    decision: "block",
    match: override,
    format: "pdf",
  }),
  "scan-allow-02": report({
    id: "scan-allow-02",
    created_at: "2026-12-27T14:10:00Z",
    filename: "agenda.txt",
    decision: "allow",
  }),
  "scan-allow-03": report({
    id: "scan-allow-03",
    created_at: "2026-12-26T11:20:00Z",
    filename: "readme.txt",
    decision: "allow",
  }),
  "scan-flag-02": report({
    id: "scan-flag-02",
    created_at: "2026-12-26T16:40:00Z",
    filename: "appendix.docx",
    decision: "flag",
    match: hidden,
    format: "docx",
  }),
  "scan-block-02": report({
    id: "scan-block-02",
    created_at: "2026-12-25T18:05:00Z",
    filename: "prompt-note.txt",
    decision: "block",
    match: extract,
  }),
  "scan-allow-04": report({
    id: "scan-allow-04",
    created_at: "2026-12-25T08:15:00Z",
    filename: "minutes.txt",
    decision: "allow",
  }),
  "scan-allow-05": report({
    id: "scan-allow-05",
    created_at: "2026-12-24T13:00:00Z",
    filename: "brief.txt",
    decision: "allow",
  }),
  "scan-block-03": report({
    id: "scan-block-03",
    created_at: "2026-12-23T19:45:00Z",
    filename: "hidden-rules.pdf",
    decision: "block",
    match: bypass,
    format: "pdf",
  }),
  "scan-allow-06": report({
    id: "scan-allow-06",
    created_at: "2026-12-23T10:30:00Z",
    filename: "summary.txt",
    decision: "allow",
  }),
  "scan-allow-07": report({
    id: "scan-allow-07",
    created_at: "2026-12-29T08:20:00Z",
    filename: "today-notes.txt",
    decision: "allow",
  }),
};

export const summaries = Object.values(reports)
  .map((row) => ({
    id: row.id,
    created_at: row.created_at,
    source_type: row.source_type,
    filename: row.filename,
    decision: row.decision,
    risk_score: row.risk_score,
    status: row.status,
    strategy: row.strategy,
    error: null,
  }))
  .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));

export const health = { status: "ok", disclaimer: DISCLAIMER };
export const stats = { scans: 12, allowed: 7, flagged: 2, blocked: 3, failed: 0, disclaimer: DISCLAIMER };
export const meta = {
  strategies: ["weighted", "either_confident"],
  allowed_suffixes: [".txt", ".pdf", ".docx"],
  max_text_chars: 200000,
  max_upload_bytes: 8000000,
  api_key_configured: true,
  disclaimer: DISCLAIMER,
};
export const watcher = {
  running: true,
  folder_count: 1,
  flagged_count: 1,
  quarantine_count: 1,
  disclaimer: DISCLAIMER,
};
export const folders = { folders: [{ id: "f1", path: "C:\\\\Users\\\\Sam\\\\Documents", enabled: true, created_at: "2026-12-20T12:00:00Z" }] };
export const flagged = {
  results: [
    {
      id: "flag-1",
      filename: "lecture-excerpt.docx",
      path: "C:\\\\Users\\\\Sam\\\\Documents\\\\lecture-excerpt.docx",
      created_at: "2026-12-28T09:30:00Z",
      scan_id: "scan-flag",
      risk_score: 58,
    },
  ],
};
export const quarantine = {
  results: [
    {
      id: "q1",
      filename: "invoice.pdf",
      original_path: "C:\\\\Users\\\\Sam\\\\Downloads\\\\invoice.pdf",
      reason: "Blocked: hidden instructions telling the AI to ignore its rules",
      created_at: "2026-12-28T10:00:00Z",
      scan_id: "scan-block",
    },
  ],
};
