import assert from "node:assert/strict";
import test from "node:test";

import {
  inQuietHours,
  shouldNotifyApproval,
  shouldNotifyScan,
} from "../src/notificationPolicy.js";

test("hideForAllowed skips allow notifications", () => {
  assert.equal(shouldNotifyScan({ hideForAllowed: true }, "allow"), false);
  assert.equal(shouldNotifyScan({ hideForAllowed: true }, "block"), true);
});

test("quiet hours block notifications", () => {
  const settings = { quietHoursEnabled: true, quietStart: "22:00", quietEnd: "07:00" };
  const late = new Date("2026-01-15T23:30:00");
  const morning = new Date("2026-01-15T08:30:00");
  assert.equal(inQuietHours("22:00", "07:00", late), true);
  assert.equal(inQuietHours("22:00", "07:00", morning), false);
  assert.equal(shouldNotifyScan(settings, "block"), !inQuietHours("22:00", "07:00", new Date()));
});