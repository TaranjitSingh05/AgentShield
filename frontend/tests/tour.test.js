import assert from "node:assert/strict";
import test from "node:test";

import {
  PRODUCT_TOUR_STEPS,
  TOUR_CLOSED,
  TOUR_SPOTLIGHT_PADDING,
  computeSpotlightRect,
  isTourActive,
  placeTourTooltip,
  reduceTourIndex,
  tourStepCount,
} from "../src/domain/tour.js";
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

test("tour index reducer supports next, back, skip, and restart", () => {
  const n = tourStepCount();
  assert.equal(reduceTourIndex(TOUR_CLOSED, { type: "open" }), 0);
  assert.equal(reduceTourIndex(0, { type: "next" }), 1);
  assert.equal(reduceTourIndex(1, { type: "back" }), 0);
  assert.equal(reduceTourIndex(0, { type: "back" }), 0);
  assert.equal(reduceTourIndex(n - 1, { type: "next" }), n - 1);
  assert.equal(reduceTourIndex(2, { type: "skip" }), TOUR_CLOSED);
  assert.equal(reduceTourIndex(TOUR_CLOSED, { type: "restart" }), 0);
  assert.equal(reduceTourIndex(2, { type: "go", index: 4 }), 4);
  assert.equal(isTourActive(0), true);
  assert.equal(isTourActive(TOUR_CLOSED), false);
});

test("computeSpotlightRect pads around the target box", () => {
  const rect = computeSpotlightRect({ top: 100, left: 50, width: 120, height: 40 });
  assert.equal(rect.top, 100 - TOUR_SPOTLIGHT_PADDING);
  assert.equal(rect.left, 50 - TOUR_SPOTLIGHT_PADDING);
  assert.equal(rect.width, 120 + TOUR_SPOTLIGHT_PADDING * 2);
  assert.equal(rect.height, 40 + TOUR_SPOTLIGHT_PADDING * 2);
});

test("placeTourTooltip stays inside the viewport and off the spotlight", () => {
  const spotlight = { top: 200, left: 80, width: 140, height: 48 };
  const tooltip = { width: 280, height: 180 };
  const viewport = { width: 1000, height: 700 };
  const pos = placeTourTooltip(spotlight, tooltip, viewport);
  assert.ok(pos.top >= 12);
  assert.ok(pos.left >= 12);
  assert.ok(pos.top + tooltip.height <= viewport.height - 12);
  assert.ok(pos.left + tooltip.width <= viewport.width - 12);
  const overlaps =
    pos.left < spotlight.left + spotlight.width &&
    pos.left + tooltip.width > spotlight.left &&
    pos.top < spotlight.top + spotlight.height &&
    pos.top + tooltip.height > spotlight.top;
  assert.equal(overlaps, false);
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