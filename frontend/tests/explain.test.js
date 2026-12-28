import assert from "node:assert/strict";
import test from "node:test";

import {
  activityDetail,
  activityLine,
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
  assert.equal(
    homeStatus({ healthError: new Error("down"), flaggedCount: 0, quarantineCount: 0 }).key,
    "stopped",
  );
  assert.equal(homeStatus({ health: { status: "ok" }, quarantineCount: 2 }).key, "attention");
  assert.equal(homeStatus({ health: { status: "ok" }, flaggedCount: 0, quarantineCount: 0 }).key, "protected");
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
