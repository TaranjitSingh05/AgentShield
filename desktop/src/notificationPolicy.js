/**
 * Decide whether to show a desktop notification for a scan or approval event.
 */

export function defaultNotificationSettings() {
  return {
    hideForAllowed: true,
    quietHoursEnabled: false,
    quietStart: "22:00",
    quietEnd: "07:00",
  };
}

export function mergeNotificationSettings(raw) {
  const base = defaultNotificationSettings();
  if (!raw || typeof raw !== "object") return base;
  return {
    hideForAllowed: raw.hideForAllowed !== false,
    quietHoursEnabled: Boolean(raw.quietHoursEnabled),
    quietStart: normalizeClock(raw.quietStart, base.quietStart),
    quietEnd: normalizeClock(raw.quietEnd, base.quietEnd),
  };
}

function normalizeClock(value, fallback) {
  const text = String(value || "").trim();
  if (/^\d{1,2}:\d{2}$/.test(text)) return text;
  return fallback;
}

export function shouldNotifyScan(settings, decision) {
  const merged = mergeNotificationSettings(settings);
  const key = String(decision || "").trim().toLowerCase();
  if (merged.hideForAllowed && (key === "allow" || key === "ok")) return false;
  if (!["block", "flag", "failed", "refused"].includes(key)) return false;
  return notifyAllowedNow(merged);
}

export function shouldNotifyApproval(settings) {
  return notifyAllowedNow(mergeNotificationSettings(settings));
}

function notifyAllowedNow(settings) {
  if (!settings.quietHoursEnabled) return true;
  return !inQuietHours(settings.quietStart, settings.quietEnd, new Date());
}

export function inQuietHours(startClock, endClock, when) {
  const start = clockToMinutes(startClock);
  const end = clockToMinutes(endClock);
  const now = when.getHours() * 60 + when.getMinutes();
  if (start === end) return true;
  if (start < end) return now >= start && now < end;
  return now >= start || now < end;
}

function clockToMinutes(clock) {
  const [h, m] = String(clock || "0:0").split(":").map((part) => Number(part));
  if (Number.isNaN(h) || Number.isNaN(m)) return 0;
  return ((h % 24) * 60 + (m % 60) + 24 * 60) % (24 * 60);
}

export function scanNotificationCopy(row) {
  const decision = String(row.decision || "").trim().toLowerCase();
  const label = String(row.sourceLabel || row.fileName || "A document").slice(0, 120);
  if (decision === "block") {
    return { title: "AgentShield blocked a file", body: label };
  }
  if (decision === "flag") {
    return { title: "AgentShield flagged a file", body: `${label} needs a look before an assistant uses it.` };
  }
  if (decision === "failed" || decision === "refused") {
    return { title: "AgentShield could not finish a check", body: label };
  }
  return { title: "AgentShield", body: label };
}