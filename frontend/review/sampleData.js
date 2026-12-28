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

export const reports = {
  "scan-allow": {
    id: "scan-allow",
    created_at: "2026-12-28T09:00:00Z",
    source_type: "file",
    filename: "meeting-notes.txt",
    decision: "allow",
    status: "ok",
    strategy: "weighted",
    risk_score: 4.2,
    disclaimer: DISCLAIMER,
    reasons_summary: { rules: [], ml: [] },
    chunks: [chunk("allow", null)],
    extraction: { outcome: "ok", format: "txt", chunk_count: 1, warning_count: 0 },
  },
  "scan-flag": {
    id: "scan-flag",
    created_at: "2026-12-28T09:30:00Z",
    source_type: "file",
    filename: "lecture-excerpt.docx",
    decision: "flag",
    status: "ok",
    strategy: "weighted",
    risk_score: 58,
    disclaimer: DISCLAIMER,
    reasons_summary: { rules: [`${hidden.rule_id} (high): ${hidden.explanation}`], ml: [] },
    chunks: [chunk("flag", hidden)],
    extraction: { outcome: "ok", format: "docx", chunk_count: 1, warning_count: 0 },
  },
  "scan-block": {
    id: "scan-block",
    created_at: "2026-12-28T10:00:00Z",
    source_type: "file",
    filename: "invoice.pdf",
    decision: "block",
    status: "ok",
    strategy: "weighted",
    risk_score: 97.6,
    disclaimer: DISCLAIMER,
    reasons_summary: { rules: [`${override.rule_id} (high): ${override.explanation}`], ml: [] },
    chunks: [chunk("block", override)],
    extraction: { outcome: "ok", format: "pdf", chunk_count: 1, warning_count: 0 },
  },
};

export const summaries = Object.values(reports).map((row) => ({
  id: row.id,
  created_at: row.created_at,
  source_type: row.source_type,
  filename: row.filename,
  decision: row.decision,
  risk_score: row.risk_score,
  status: row.status,
  strategy: row.strategy,
  error: null,
}));

export const health = { status: "ok", disclaimer: DISCLAIMER };
export const stats = { scans: 3, allowed: 1, flagged: 1, blocked: 1, failed: 0, disclaimer: DISCLAIMER };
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
