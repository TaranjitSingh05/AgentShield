import assert from "node:assert/strict";
import test from "node:test";

import {
  outcomeMix,
  plainCategory,
  scansByDay,
  sparkCeiling,
  threatTypeCounts,
} from "../src/domain/homeCharts.js";

test("outcome mix keeps allow, review, and block counts in plain labels", () => {
  assert.deepEqual(outcomeMix({ allowed: 4, flagged: 2, blocked: 1 }), [
    { key: "allow", label: "Allowed", value: 4 },
    { key: "flag", label: "Needs review", value: 2 },
    { key: "block", label: "Blocked", value: 1 },
  ]);
});

test("scans by day buckets recent results and ignores older rows", () => {
  const now = new Date("2026-12-29T15:00:00");
  const series = scansByDay(
    [
      { created_at: "2026-12-29T09:00:00" },
      { created_at: "2026-12-29T11:00:00" },
      { created_at: "2026-12-28T18:00:00" },
      { created_at: "2026-12-20T18:00:00" },
    ],
    7,
    now,
  );
  assert.equal(series.length, 7);
  assert.equal(series[6].value, 2);
  assert.equal(series[5].value, 1);
  assert.equal(
    series.reduce((sum, item) => sum + item.value, 0),
    3,
  );
  assert.equal(sparkCeiling(series), 2);
});

test("threat types count each category once per document and use plain words", () => {
  const rows = threatTypeCounts([
    {
      chunks: [
        {
          rules: {
            matches: [
              { category: "instruction override" },
              { category: "instruction override" },
              { category: "hidden or embedded instructions" },
            ],
          },
        },
      ],
    },
    {
      chunks: [{ rules: { matches: [{ category: "instruction override" }] } }],
    },
  ]);
  assert.equal(rows[0].label, "Told the AI to ignore its rules");
  assert.equal(rows[0].value, 2);
  assert.equal(rows[1].label, "Hid instructions in the document");
  assert.equal(plainCategory("safety bypass"), "Tried to get around safety rules");
});
