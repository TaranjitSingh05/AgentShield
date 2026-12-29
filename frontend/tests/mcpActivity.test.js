import assert from "node:assert/strict";
import test from "node:test";

import { mcpActivitySummary, mcpWhatToDoNow } from "../src/domain/mcpActivity.js";

test("mcp activity lines stay plain and include what to do", () => {
  const row = {
    tool: "secure_read_document",
    sourceType: "file",
    sourceLabel: "invoice.pdf",
    decision: "block",
  };
  assert.match(mcpActivitySummary(row), /blocked/i);
  assert.match(mcpWhatToDoNow(row), /Do not let your assistant/i);
});