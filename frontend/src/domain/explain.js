import { asText, stringList } from "./view.js";

const CATEGORY_CLAUSE = {
  "instruction override": "had hidden instructions telling the AI to ignore its rules",
  "system prompt extraction": "tried to make the AI reveal its hidden instructions",
  "role manipulation": "tried to make the AI pretend to be someone else",
  "safety bypass": "tried to get around safety rules",
  "data exfiltration": "tried to send information somewhere it should not go",
  "hidden or embedded instructions": "had hidden instructions tucked into the document",
};

const DETECTOR_NAMES = {
  rules: "the pattern checker",
  ml: "the language checker",
  system: "AgentShield",
};

export function displayName(row) {
  const name = asText(row && row.filename);
  if (name) return name;
  if (row && row.source_type === "text") return "pasted text";
  if (row && row.source_type === "watcher") return "a watched file";
  return "this document";
}

export function decisionHeading(decision, status) {
  if (status === "failed") return "This check did not finish";
  const key = normalize(decision);
  if (key === "block") return "Blocked";
  if (key === "flag") return "Needs review";
  if (key === "allow") return "Allowed";
  return "Checked";
}

export function whatToDoNow(decision, status) {
  const rec = recommendation(decision, status);
  return { line: rec.title, detail: rec.body };
}

export function recommendation(decision, status) {
  if (status === "failed") {
    return {
      title: "Don't let your assistant use this file",
      body: "The check failed, so AgentShield cannot tell what is in it. Treat it as blocked.",
    };
  }
  const key = normalize(decision);
  if (key === "block") {
    return {
      title: "Don't let your assistant use this file",
      body: "Hold it back until a person you trust has reviewed it. AgentShield already stopped it from passing the checkpoint.",
    };
  }
  if (key === "flag") {
    return {
      title: "Review before using",
      body: "Look at the highlighted parts. If they look like instructions to the AI rather than normal writing, do not send the file to your assistant.",
    };
  }
  if (key === "allow") {
    return {
      title: "Safe to use as far as AgentShield can tell",
      body: "No known prompt-injection pattern stood out. Detection is not guaranteed, so stay cautious with sensitive files.",
    };
  }
  return {
    title: "Review before using",
    body: "AgentShield could not classify this clearly. Do not send it to an assistant until you have looked at it.",
  };
}

export function whatHappened(row) {
  const name = displayName(row);
  if (row && row.status === "failed") {
    return `AgentShield could not finish checking ${name}.`;
  }
  const key = normalize(row && row.decision);
  if (key === "block") return `AgentShield blocked ${name} so your assistant should not read it.`;
  if (key === "flag") return `AgentShield marked ${name} for a human look before an assistant uses it.`;
  if (key === "allow") return `AgentShield allowed ${name} through the checkpoint.`;
  return `AgentShield checked ${name}.`;
}

export function whySentences(detail) {
  const source = detail && typeof detail === "object" ? detail : {};
  if (source.status === "failed") {
    const error = asText(source.error);
    return error
      ? [`The check stopped: ${plainReasonLine(error)}.`]
      : ["The check stopped before a decision could be trusted."];
  }
  const categories = matchCategories(source);
  const lines = [];
  if (categories.length > 0) {
    const unique = [...new Set(categories.map((item) => CATEGORY_CLAUSE[item] || "looked like instructions meant for an AI"))];
    lines.push(`It ${unique.slice(0, 2).join(", and it ")}.`);
  }
  const explanations = evidenceQuotes(source).map((item) => item.text);
  if (lines.length === 0 && explanations.length > 0) {
    lines.push(plainReasonLine(explanations[0]));
    if (explanations[1]) lines.push(plainReasonLine(explanations[1]));
  }
  if (lines.length === 0) {
    const summary = firstSummaryLines(source);
    if (summary.length > 0) lines.push(...summary.slice(0, 2).map(plainReasonLine));
  }
  if (lines.length === 0) {
    const key = normalize(source.decision);
    if (key === "allow") {
      lines.push("Nothing in this check matched a known hidden-instruction pattern.");
    } else {
      lines.push("The checkpoint found language that looked like it was aimed at an AI assistant, not at a person reading the file.");
    }
  }
  return lines.slice(0, 2);
}

export function activityLine(row, detail) {
  const heading = decisionHeading(row && row.decision, row && row.status);
  return `${heading}: ${activityDetail(row, detail)}`;
}

export function activityDetail(row, detail) {
  const name = displayName(row);
  const source = detail && typeof detail === "object" ? detail : row;
  const categories = matchCategories(source);
  if (row && row.status === "failed") {
    return `${name} could not be checked, so it should not go to an assistant.`;
  }
  if (categories[0] && CATEGORY_CLAUSE[categories[0]]) {
    return `${name} ${CATEGORY_CLAUSE[categories[0]]}.`;
  }
  const why = whySentences(source)[0] || "";
  const clipped = why.replace(/\.$/, "");
  const key = normalize(row && row.decision);
  if (key === "allow") return `${name} — no known hidden instructions stood out.`;
  if (clipped) return `${name} — ${clipped.charAt(0).toLowerCase()}${clipped.slice(1)}.`;
  return `${name}.`;
}

export function evidenceQuotes(detail) {
  const quotes = [];
  const seen = new Set();
  const chunks = detail && Array.isArray(detail.chunks) ? detail.chunks : [];
  for (const chunk of chunks) {
    const matches = chunk && chunk.rules && Array.isArray(chunk.rules.matches) ? chunk.rules.matches : [];
    for (const match of matches) {
      const text = asText(match.explanation);
      if (!text || seen.has(text)) continue;
      seen.add(text);
      quotes.push({
        text,
        category: asText(match.category),
        ruleId: asText(match.rule_id),
        severity: asText(match.severity),
      });
    }
  }
  if (quotes.length === 0) {
    for (const line of firstSummaryLines(detail)) {
      const text = stripRulePrefix(line);
      if (!text || seen.has(text)) continue;
      seen.add(text);
      quotes.push({ text, category: "", ruleId: "", severity: "" });
    }
  }
  return quotes;
}

export function highlightSegments(preview, quotes) {
  const text = typeof preview === "string" ? preview : "";
  if (!text) return [];
  const needles = [];
  for (const quote of quotes || []) {
    const snippet = asText(quote.text);
    if (snippet && snippet.length >= 12 && text.toLowerCase().includes(snippet.toLowerCase())) {
      needles.push(snippet);
    }
  }
  if (needles.length === 0) {
    return [{ text, highlight: false }];
  }
  return splitHighlights(text, needles);
}

export function attentionCaption(items) {
  const list = Array.isArray(items) ? items : [];
  const watcherError = list.some((item) => item && item.kind === "watcher_error");
  const flagged = list.filter((item) => item && item.kind === "flagged").length;
  const blocked = list.filter((item) => item && item.kind === "blocked").length;
  const failed = list.filter((item) => item && item.kind === "failed").length;
  const held = list.filter((item) => item && item.kind === "quarantine").length;
  const other = list.length - (watcherError ? 1 : 0);
  if (list.length === 0) return "Checkpoint is on";
  if (other === 0 && watcherError) return "Last folder check failed";
  if (flagged && !blocked && !failed && !held && !watcherError) {
    return flagged === 1 ? "1 flagged scan to review" : `${flagged} flagged scans to review`;
  }
  if (held && !flagged && !blocked && !failed) {
    return held === 1 ? "1 file held to review" : `${held} files held to review`;
  }
  if (blocked && !flagged && !failed && !held) {
    return blocked === 1 ? "1 blocked scan to review" : `${blocked} blocked scans to review`;
  }
  if (failed && !flagged && !blocked && !held) {
    return failed === 1 ? "1 failed scan to review" : `${failed} failed scans to review`;
  }
  return list.length === 1 ? "1 item to review" : `${list.length} items to review`;
}

export function homeStatus({
  health,
  healthError,
  services,
  watcher,
  items,
  flaggedCount,
  quarantineCount,
  protectionPaused = false,
  protectionPauseCaption = "",
}) {
  if (protectionPaused) {
    const caption =
      protectionPauseCaption ||
      "Scans still run, but block, flag, and hold actions are not enforced until you turn protection back on.";
    return {
      key: "paused",
      title: "Protection paused",
      caption: "Checkpoint is off",
      reason: caption,
      actionLabel: "Turn protection on",
      actionKind: "resume_protection",
      items: [],
    };
  }
  const backend = services && services.backend;
  const backendDown =
    Boolean(backend) && !["running", "ready"].includes(normalize(backend.status));
  const apiDown = Boolean(healthError) || (health && health.status && health.status !== "ok");
  if (backendDown || apiDown) {
    const detail = asText(backend && backend.detail);
    return {
      key: "stopped",
      title: "Needs attention",
      caption: "Scan service is not running",
      reason: detail
        ? `AgentShield is not running. ${detail}`
        : "AgentShield is not running. Start the desktop app, then click Try again.",
      actionLabel: "Try again",
      actionKind: "retry",
      items: [],
    };
  }
  const list = normalizeAttentionItems({ items, flaggedCount, quarantineCount, watcher });
  if (list.length > 0) {
    const first = list[0];
    return {
      key: "attention",
      title: "Needs attention",
      caption: attentionCaption(list),
      reason: first.reason || attentionCaption(list),
      actionLabel: first.action_label || "Review items",
      actionHref: first.href || "#/history",
      items: list,
    };
  }
  const watching = watcher && watcher.running ? "Folder watching is on. " : "";
  return {
    key: "protected",
    title: "Protected",
    caption: "Checkpoint is on",
    reason: `${watching}AgentShield is checking documents before they reach your assistant. Detection is not guaranteed.`,
    actionLabel: "Check a file",
    actionHref: "#/scan",
    items: [],
  };
}

function normalizeAttentionItems({ items, flaggedCount, quarantineCount, watcher }) {
  if (Array.isArray(items)) {
    const list = [...items];
    if (watcher && watcher.last_error && !list.some((item) => item && item.kind === "watcher_error")) {
      list.unshift({
        kind: "watcher_error",
        reason: "The last folder check did not finish. AgentShield will try again.",
        href: "#/watched",
        action_label: "Open watched folders",
        reviewable: false,
      });
    }
    return list;
  }
  const held = Number(quarantineCount) || 0;
  const flagged = Number(flaggedCount) || 0;
  const legacy = [];
  if (watcher && watcher.last_error) {
    legacy.push({
      kind: "watcher_error",
      reason: "The last folder check did not finish. AgentShield will try again.",
      href: "#/watched",
      reviewable: false,
    });
  }
  if (held > 0) {
    legacy.push({
      kind: "quarantine",
      reason:
        held === 1
          ? "One file is being held so an assistant cannot read it."
          : `${held} files are being held so an assistant cannot read them.`,
      href: "#/quarantine",
    });
  }
  if (flagged > 0) {
    legacy.push({
      kind: "flagged",
      reason:
        flagged === 1
          ? "One file needs a look before you let an assistant use it."
          : `${flagged} files need a look before you let an assistant use them.`,
      href: "#/watched",
    });
  }
  return legacy;
}

export function jargonLabel(term) {
  const table = {
    "risk score": "How strongly the checkpoint reacted (0–100). Higher means more concern.",
    "malicious probability": "How much the language checker thought this looked like an attack, from 0 to 1.",
    chunk: "A section of the document. Long files are split so each part can be checked.",
    SVM: "A statistical model used as one of the language checkers.",
    strategy: "How the pattern checker and the language checker are combined.",
    MCP: "A plug so Cursor or Claude Desktop can ask AgentShield to read a file for them.",
  };
  return table[term] || "";
}

export function glossary() {
  return [
    {
      term: "Allow",
      body: "The checkpoint did not find a known hidden-instruction pattern. You can use the file with an assistant as far as AgentShield can tell. That is not a guarantee.",
    },
    {
      term: "Flag (Needs review)",
      body: "Something looks off, but it might be ordinary writing. Read the highlighted parts yourself before you let an assistant use the file.",
    },
    {
      term: "Block",
      body: "The checkpoint treated this as unsafe to send to an assistant. Do not let your assistant use the file. Held copies stay on your PC; AgentShield does not delete them.",
    },
  ];
}

export function matchCategories(detail) {
  const found = [];
  const chunks = detail && Array.isArray(detail.chunks) ? detail.chunks : [];
  for (const chunk of chunks) {
    const matches = chunk && chunk.rules && Array.isArray(chunk.rules.matches) ? chunk.rules.matches : [];
    for (const match of matches) {
      const category = asText(match.category);
      if (category) found.push(category);
    }
  }
  return found;
}

export function detectorPlain(key) {
  return DETECTOR_NAMES[normalize(key)] || asText(key) || "a checker";
}

export function plainReasonLine(value) {
  return stripRulePrefix(asText(value));
}

function firstSummaryLines(detail) {
  const summary = detail && detail.reasons_summary && typeof detail.reasons_summary === "object" ? detail.reasons_summary : {};
  const lines = [];
  for (const key of ["rules", "ml", "system"]) {
    lines.push(...stringList(summary[key]));
  }
  for (const [key, reasons] of Object.entries(summary)) {
    if (key === "rules" || key === "ml" || key === "system") continue;
    lines.push(...stringList(reasons));
  }
  return lines;
}

function stripRulePrefix(value) {
  return value.replace(/^[a-z0-9_]+ \((?:low|medium|high|critical)\):\s*/i, "").trim();
}

function splitHighlights(text, needles) {
  const lower = text.toLowerCase();
  const ranges = [];
  for (const needle of needles) {
    const target = needle.toLowerCase();
    let from = 0;
    while (from < lower.length) {
      const at = lower.indexOf(target, from);
      if (at === -1) break;
      ranges.push([at, at + needle.length]);
      from = at + needle.length;
    }
  }
  ranges.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  const merged = [];
  for (const range of ranges) {
    const last = merged[merged.length - 1];
    if (last && range[0] <= last[1]) last[1] = Math.max(last[1], range[1]);
    else merged.push([...range]);
  }
  const parts = [];
  let cursor = 0;
  for (const [start, end] of merged) {
    if (start > cursor) parts.push({ text: text.slice(cursor, start), highlight: false });
    parts.push({ text: text.slice(start, end), highlight: true });
    cursor = end;
  }
  if (cursor < text.length) parts.push({ text: text.slice(cursor), highlight: false });
  return parts;
}

function normalize(value) {
  return typeof value === "string" ? value.trim().toLowerCase() : "";
}
