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
    routeHash: "#/",
  },
  {
    id: "help",
    target: '[data-tour="nav-help"]',
    title: "Help",
    body: "Open Help for word definitions, or run this tour again whenever you like.",
  },
];

export const TOUR_SPOTLIGHT_PADDING = 6;
/** Match `.shell { grid-template-columns: 236px 1fr }` plus padding. */
export const TOUR_NAV_CLEARANCE = 248;

export function tourStepCount() {
  return PRODUCT_TOUR_STEPS.length;
}

/** @param {{ top: number, left: number, width: number, height: number }} box */
export function computeSpotlightRect(box, padding = TOUR_SPOTLIGHT_PADDING) {
  return {
    top: box.top - padding,
    left: box.left - padding,
    width: box.width + padding * 2,
    height: box.height + padding * 2,
  };
}

const TOUR_PLACEMENT_ORDER = ["right", "bottom", "left", "top"];

function rectsOverlap(a, b) {
  return (
    a.left < b.left + b.width &&
    a.left + a.width > b.left &&
    a.top < b.top + b.height &&
    a.top + a.height > b.top
  );
}

function placementOrderFor(spotlight, viewport) {
  const centerX = spotlight.left + spotlight.width / 2;
  const centerY = spotlight.top + spotlight.height / 2;
  if (centerX < viewport.width * 0.38) return ["right", "top", "bottom", "left"];
  if (centerX > viewport.width * 0.62) return ["left", "top", "bottom", "right"];
  if (centerY > viewport.height * 0.72) return ["top", "right", "left", "bottom"];
  if (centerY < viewport.height * 0.28) return ["bottom", "right", "left", "top"];
  return TOUR_PLACEMENT_ORDER;
}

/**
 * Pick tooltip position beside the spotlight without covering it.
 * @param {{ top: number, left: number, width: number, height: number }} spotlight
 * @param {{ width: number, height: number }} tooltip
 * @param {{ width: number, height: number }} viewport
 * @param {number} [gap]
 */
export function placeTourTooltip(spotlight, tooltip, viewport, gap = 14) {
  const margin = 12;
  const spotlightBox = {
    top: spotlight.top,
    left: spotlight.left,
    width: spotlight.width,
    height: spotlight.height,
  };
  const order = placementOrderFor(spotlight, viewport);

  const candidates = order.map((side) => {
    let top = 0;
    let left = 0;
    if (side === "right") {
      left = spotlight.left + spotlight.width + gap;
      top = spotlight.top;
      if (spotlight.left < viewport.width * 0.34) {
        left = Math.max(left, spotlight.left + spotlight.width + gap);
      }
    } else if (side === "left") {
      left = spotlight.left - tooltip.width - gap;
      top = spotlight.top;
    } else if (side === "bottom") {
      left = spotlight.left + spotlight.width / 2 - tooltip.width / 2;
      top = spotlight.top + spotlight.height + gap;
    } else {
      left = spotlight.left + spotlight.width / 2 - tooltip.width / 2;
      top = spotlight.top - tooltip.height - gap;
    }

    const unclamped = { top, left };
    left = Math.min(Math.max(margin, left), viewport.width - tooltip.width - margin);
    top = Math.min(Math.max(margin, top), viewport.height - tooltip.height - margin);

    const tooltipBox = { top, left, width: tooltip.width, height: tooltip.height };
    const overlapsSpotlight = rectsOverlap(tooltipBox, spotlightBox);
    const fits =
      left >= margin &&
      top >= margin &&
      left + tooltip.width <= viewport.width - margin &&
      top + tooltip.height <= viewport.height - margin;
    const shift = Math.abs(left - unclamped.left) + Math.abs(top - unclamped.top);

    let score = 0;
    if (fits) score += 2000;
    if (!overlapsSpotlight) score += 1500;
    score -= shift;
    return { side, top, left, score, fits, overlapsSpotlight };
  });

  const nonOverlapping = candidates.filter((c) => !c.overlapsSpotlight && c.fits);
  const pool = nonOverlapping.length ? nonOverlapping : candidates.filter((c) => c.fits);
  const best = (pool.length ? pool : candidates).sort((a, b) => b.score - a.score)[0];
  let { top, left, side } = best;
  if (spotlight.left + spotlight.width <= TOUR_NAV_CLEARANCE + 4) {
    left = Math.max(left, TOUR_NAV_CLEARANCE + gap);
    left = Math.min(left, viewport.width - tooltip.width - margin);
    top = Math.min(Math.max(margin, spotlight.top), viewport.height - tooltip.height - margin);
    side = "right";
  }
  const tooltipBox = { top, left, width: tooltip.width, height: tooltip.height };
  if (rectsOverlap(tooltipBox, spotlightBox)) {
    left = Math.min(
      Math.max(TOUR_NAV_CLEARANCE + gap, spotlight.left + spotlight.width + gap),
      viewport.width - tooltip.width - margin,
    );
    top = Math.min(Math.max(margin, spotlight.top), viewport.height - tooltip.height - margin);
  }
  return { placement: side, top, left };
}

export const TOUR_CLOSED = -1;

/**
 * Pure tour index transitions for tests (index -1 = closed).
 * @param {number} index
 * @param {{ type: string, index?: number }} action
 */
export function reduceTourIndex(index, action, stepCount = tourStepCount()) {
  switch (action.type) {
    case "next":
      if (index < 0) return 0;
      return Math.min(index + 1, stepCount - 1);
    case "back":
      if (index <= 0) return 0;
      return index - 1;
    case "restart":
      return 0;
    case "skip":
    case "finish":
      return TOUR_CLOSED;
    case "go":
      if (typeof action.index !== "number") return index;
      return Math.max(0, Math.min(action.index, stepCount - 1));
    case "open":
      return index < 0 ? 0 : index;
    default:
      return index;
  }
}

export function isTourActive(index) {
  return index >= 0 && index < tourStepCount();
}