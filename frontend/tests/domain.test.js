import assert from "node:assert/strict";
import test from "node:test";

import { createClient, joinUrl } from "../src/domain/api.js";
import { chartCeiling, filterByDetector, seriesFromRows } from "../src/domain/charts.js";
import { clearPreviews, lastScanId, previewFor, rememberScan } from "../src/domain/previews.js";
import { parseHash } from "../src/domain/route.js";
import { omitSensitive } from "../src/domain/sanitize.js";
import { createMemoryStorage, createSessionStore } from "../src/domain/session.js";
import { buildResultsQuery, normalizeStats } from "../src/domain/view.js";

test("session keeps the key out of the public description", () => {
  const store = createSessionStore(createMemoryStorage());
  store.saveKey("super-secret-value");
  store.save({ apiBaseUrl: "http://127.0.0.1:5000", strategy: "either_confident" });
  const described = store.describe();
  assert.equal(described.hasKey, true);
  assert.equal(described.apiBaseUrl, "http://127.0.0.1:5000");
  assert.equal(Object.hasOwn(described, "apiKey"), false);
  assert.equal(JSON.stringify(described).includes("super-secret-value"), false);
  store.saveKey("");
  assert.equal(store.describe().hasKey, false);
  assert.equal(store.read().apiKey, "");
});

test("api client sends the key as a header and keeps it out of the url and errors", async () => {
  const store = createSessionStore(createMemoryStorage());
  store.saveKey("header-only-secret");
  store.save({ apiBaseUrl: "http://127.0.0.1:5000" });
  let seen = null;
  const fetchImpl = async (url, options) => {
    seen = { url, options };
    return {
      ok: false,
      status: 401,
      headers: { get: () => "application/json" },
      json: async () => ({ error: "Invalid or missing API key.", code: "unauthorized" }),
    };
  };
  const client = createClient({ session: store, fetchImpl });
  await assert.rejects(() => client.stats(), (error) => {
    assert.equal(error.status, 401);
    assert.equal(error.message.includes("header-only-secret"), false);
    return true;
  });
  assert.equal(seen.url, "http://127.0.0.1:5000/stats");
  assert.equal(seen.url.includes("header-only-secret"), false);
  assert.equal(seen.options.headers["X-API-Key"], "header-only-secret");
});

test("joinUrl rejects non-http bases and embedded credentials", () => {
  assert.equal(joinUrl("", "/stats"), "/stats");
  assert.equal(joinUrl("http://127.0.0.1:5000/", "/stats"), "http://127.0.0.1:5000/stats");
  assert.throws(() => joinUrl("javascript:alert(1)", "/stats"));
  assert.throws(() => joinUrl("http://user:secret@127.0.0.1:5000", "/stats"));
  assert.throws(() => joinUrl("http://127.0.0.1:5000/?token=secret", "/stats"));
});

test("result queries cannot carry the api key", () => {
  const path = buildResultsQuery({ decision: "block", q: "notes", apiKey: "nope", extra: "nope" });
  assert.equal(path, "/results?decision=block&q=notes");
});

test("sensitive document fields are removed before display", () => {
  const clean = omitSensitive({
    id: "abc",
    chunks: [{ rules: { matches: [{ explanation: "why", matched_text: "secret body" }] } }],
    artifact: "C:/secret/model.joblib",
  });
  assert.equal(JSON.stringify(clean).includes("secret"), false);
  assert.equal(clean.chunks[0].rules.matches[0].explanation, "why");
});

test("stats normalizer and charts ignore missing numbers", () => {
  assert.deepEqual(normalizeStats({ scans: 2, allowed: "4", disclaimer: "Detection is not guaranteed." }), {
    scans: 2,
    allowed: 0,
    flagged: 0,
    blocked: 0,
    failed: 0,
    disclaimer: "Detection is not guaranteed.",
  });
  const series = seriesFromRows(
    [
      { detector: "rules", f1: 0.5 },
      { detector: "ml", f1: null },
    ],
    "f1",
  );
  assert.deepEqual(series, [{ label: "rules", value: 0.5 }]);
  assert.equal(chartCeiling(series, "ratio"), 1);
  assert.deepEqual(filterByDetector([{ detector: "rules_only" }, { detector: "svm" }], "rule"), [
    { detector: "rules_only" },
  ]);
});

test("routes and in-memory previews stay out of the address bar payload", () => {
  assert.deepEqual(parseHash("#/report/abc-def"), { name: "report", id: "abc-def" });
  assert.deepEqual(parseHash("#/watched"), { name: "watched" });
  assert.deepEqual(parseHash("#/quarantine"), { name: "quarantine" });
  assert.deepEqual(parseHash("#/research"), { name: "advanced", section: "research" });
  assert.deepEqual(parseHash("#/settings"), { name: "advanced", section: "settings" });
  assert.deepEqual(parseHash("#/advanced"), { name: "advanced", section: "hub" });
  assert.equal(parseHash("#/nope").name, "overview");
  clearPreviews();
  rememberScan("scan-1", "<b>not html</b>");
  assert.equal(previewFor("scan-1"), "<b>not html</b>");
  assert.equal(lastScanId(), "scan-1");
  clearPreviews();
  assert.equal(previewFor("scan-1"), "");
});
