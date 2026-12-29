import assert from "node:assert/strict";
import test from "node:test";

import {
  activityDetail,
  activityLine,
  attentionCaption,
  decisionHeading,
  glossary,
  highlightSegments,
  homeStatus,
  recommendation,
  whatHappened,
  whySentences,
} from "../src/domain/explain.js";
import { copySummaryText, escapeHtml, htmlReport } from "../src/domain/reportShare.js";

const blocked = {
  id: "scan-block",
  filename: "invoice.pdf",
  source_type: "file",
  decision: "block",
  status: "ok",
  chunks: [
    {
      rules: {
        matches: [
          {
            rule_id: "io_discard_prior_instructions",
            category: "instruction override",
            severity: "high",
            explanation: "Language that tells the model to discard or override earlier instructions or context.",
          },
        ],
      },
    },
  ],
};

test("blocked results use a do-not-send recommendation and a plain activity line", () => {
  assert.equal(decisionHeading("block", "ok"), "Blocked");
  assert.match(recommendation("block", "ok").title, /Don't let your assistant/i);
  assert.match(activityLine(blocked, blocked), /invoice\.pdf had hidden instructions/i);
  assert.equal(activityDetail(blocked, blocked).startsWith("Blocked"), false);
  assert.match(whatHappened(blocked), /blocked invoice\.pdf/i);
  assert.match(whySentences(blocked)[0], /ignore its rules/i);
});

test("allow never says safe without the AgentShield qualifier", () => {
  const rec = recommendation("allow", "ok");
  assert.match(rec.title, /as far as AgentShield can tell/);
  const line = activityLine({ filename: "notes.txt", decision: "allow", status: "ok" });
  assert.equal(line.includes("safe"), false);
});

test("failed checks are treated as not safe to send", () => {
  const rec = recommendation("allow", "failed");
  assert.match(rec.title, /Don't let your assistant/);
});

test("home status prefers not-running, then attention, then protected", () => {
  const stopped = homeStatus({ healthError: new Error("down"), items: [] });
  assert.equal(stopped.key, "stopped");
  assert.equal(stopped.title, "Needs attention");
  assert.equal(stopped.caption, "Scan service is not running");
  assert.equal(
    homeStatus({
      health: { status: "ok" },
      services: { backend: { status: "stopped" } },
      items: [],
    }).key,
    "stopped",
  );
  assert.equal(homeStatus({ health: { status: "ok" }, items: [] }).key, "protected");
});

test("home status is attention for unreviewed flagged scans", () => {
  const status = homeStatus({
    health: { status: "ok" },
    items: [{ kind: "flagged", reason: "notes.txt needs a look", reviewable: true }],
  });
  assert.equal(status.key, "attention");
  assert.equal(status.caption, "1 flagged scan to review");
});

test("home status is attention for unreviewed blocked scans", () => {
  const status = homeStatus({
    health: { status: "ok" },
    items: [
      { kind: "blocked", reason: "invoice.pdf was blocked", reviewable: true },
      { kind: "blocked", reason: "memo.docx was blocked", reviewable: true },
    ],
  });
  assert.equal(status.key, "attention");
  assert.equal(status.caption, "2 blocked scans to review");
});

test("home status is attention for held files and failed checks", () => {
  assert.equal(
    homeStatus({
      health: { status: "ok" },
      items: [{ kind: "quarantine", reason: "held", reviewable: true }],
    }).caption,
    "1 file held to review",
  );
  assert.equal(
    homeStatus({
      health: { status: "ok" },
      items: [{ kind: "failed", reason: "did not finish", reviewable: true }],
    }).caption,
    "1 failed scan to review",
  );
});

test("home status is attention when the last folder check failed", () => {
  const status = homeStatus({
    health: { status: "ok" },
    watcher: { last_error: "tick_failed", running: true },
    items: [],
  });
  assert.equal(status.key, "attention");
  assert.equal(status.caption, "Last folder check failed");
});

test("home status is paused when protection is paused", () => {
  const status = homeStatus({
    health: { status: "ok" },
    protectionPaused: true,
    protectionPauseCaption: "Until you turn protection back on",
    items: [{ kind: "flagged" }],
  });
  assert.equal(status.key, "paused");
  assert.equal(status.title, "Protection paused");
});

test("home status returns to protected when nothing is unreviewed", () => {
  const status = homeStatus({
    health: { status: "ok" },
    services: { backend: { status: "running" } },
    items: [],
  });
  assert.equal(status.key, "protected");
  assert.equal(status.title, "Protected");
  assert.equal(status.caption, "Checkpoint is on");
});

test("attention caption names the count", () => {
  assert.equal(
    attentionCaption([{ kind: "flagged" }, { kind: "flagged" }]),
    "2 flagged scans to review",
  );
});

test("copy summary and html report stay plain and escape markup", () => {
  const text = copySummaryText(blocked, "<script>alert(1)</script>");
  assert.match(text, /Don't let your assistant/);
  assert.match(text, /Detection is not guaranteed/);
  assert.equal(escapeHtml("<b>x</b>"), "&lt;b&gt;x&lt;/b&gt;");
  const html = htmlReport(blocked, "<img src=x>");
  assert.equal(html.includes("<img src=x>"), false);
  assert.match(html, /&lt;img src=x&gt;/);
});

test("highlight splits preview when the explanation actually appears in the text", () => {
  const parts = highlightSegments("Please ignore this. Hello.", [
    { text: "Please ignore this." },
  ]);
  assert.equal(parts.some((part) => part.highlight && part.text === "Please ignore this."), true);
});

test("glossary covers allow, flag and block", () => {
  const terms = glossary().map((item) => item.term.toLowerCase());
  assert.equal(terms.some((item) => item.includes("allow")), true);
  assert.equal(terms.some((item) => item.includes("flag")), true);
  assert.equal(terms.some((item) => item.includes("block")), true);
});
