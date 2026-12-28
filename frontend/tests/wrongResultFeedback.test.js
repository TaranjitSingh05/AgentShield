import { describe, expect, it, beforeEach } from "vitest";
import {
  exportWrongResultReportsJson,
  listWrongResultReports,
  saveWrongResultReport,
} from "../src/domain/wrongResultFeedback.js";

describe("wrongResultFeedback", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("stores and exports local wrong-result reports", () => {
    saveWrongResultReport({
      scan_id: "abc",
      decision: "block",
      status: "ok",
      filename: "note.txt",
      comment: "should have been allow",
    });
    expect(listWrongResultReports()).toHaveLength(1);
    const exported = JSON.parse(exportWrongResultReportsJson());
    expect(exported[0].comment).toBe("should have been allow");
  });
});