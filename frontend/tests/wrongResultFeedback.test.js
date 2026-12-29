import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";

import { createMemoryStorage } from "../src/domain/session.js";
import {
  exportWrongResultReportsJson,
  listWrongResultReports,
  saveWrongResultReport,
} from "../src/domain/wrongResultFeedback.js";

describe("wrongResultFeedback", () => {
  beforeEach(() => {
    globalThis.window = { localStorage: createMemoryStorage() };
  });

  afterEach(() => {
    delete globalThis.window;
  });

  it("stores and exports local wrong-result reports", () => {
    saveWrongResultReport({
      scan_id: "abc",
      decision: "block",
      status: "ok",
      filename: "note.txt",
      comment: "should have been allow",
    });
    assert.equal(listWrongResultReports().length, 1);
    const exported = JSON.parse(exportWrongResultReportsJson());
    assert.equal(exported[0].comment, "should have been allow");
  });
});