export const PRODUCT_TOUR_STEPS = [
  {
    id: "status",
    target: '[data-tour="status"]',
    title: "Protection status",
    body: "This shows whether the checkpoint is on, paused, or needs your attention. Click it to review items waiting for you.",
  },
  {
    id: "scan",
    target: '[data-tour="nav-scan"]',
    title: "Check a file",
    body: "Drop a document or paste text here any time. You will see a plain explanation and what to do next.",
  },
  {
    id: "activity",
    target: '[data-tour="nav-activity"]',
    title: "Activity",
    body: "Every check on this PC is listed here. Open a row for the full story, copy a summary, or save a report.",
  },
  {
    id: "pause",
    target: '[data-tour="pause-control"]',
    title: "Pause protection",
    body: "Need a short break? Pause enforcement for 15 minutes, an hour, or until you turn it back on. Scans still run; blocks and holds wait until you resume.",
  },
  {
    id: "help",
    target: '[data-tour="nav-help"]',
    title: "Help",
    body: "Open Help for word definitions, or run this tour again whenever you like.",
  },
];

export function tourStepCount() {
  return PRODUCT_TOUR_STEPS.length;
}