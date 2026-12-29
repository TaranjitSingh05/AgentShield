import assert from "node:assert/strict";
import test from "node:test";

import { PRODUCT_TOUR_STEPS, tourStepCount } from "../src/domain/tour.js";
import { mcpRowAsShareDetail } from "../src/domain/mcpShare.js";
import { copySummaryText } from "../src/domain/reportShare.js";

test("product tour has four or five steps with real targets", () => {
  assert.ok(tourStepCount() >= 4);
  assert.ok(tourStepCount() <= 5);
  for (const step of PRODUCT_TOUR_STEPS) {
    assert.match(step.target, /data-tour/);
    assert.ok(step.title.length > 3);
    assert.ok(step.body.length > 10);
  }
});

test("mcp share detail supports copy summary", () => {
  const detail = mcpRowAsShareDetail({
    tool: "secure_read_document",
    sourceType: "file",
    sourceLabel: "memo.txt",
    decision: "block",
    timestamp: "2026-01-01T12:00:00Z",
  });
  const text = copySummaryText(detail);
  assert.match(text, /What to do now/);
  assert.match(text, /memo\.txt/);
});