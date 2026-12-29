import { useEffect, useLayoutEffect, useState } from "react";
import { PRODUCT_TOUR_STEPS } from "../domain/tour.js";

export function ProductTour({ active, stepIndex, onStep, onSkip, onFinish }) {
  const [rect, setRect] = useState(null);
  const step = PRODUCT_TOUR_STEPS[stepIndex];

  useLayoutEffect(() => {
    if (!active || !step) {
      setRect(null);
      return undefined;
    }
    const node = document.querySelector(step.target);
    if (!node) {
      setRect(null);
      return undefined;
    }
    node.scrollIntoView({ block: "nearest", behavior: "smooth" });
    const update = () => {
      const box = node.getBoundingClientRect();
      setRect({
        top: box.top,
        left: box.left,
        width: box.width,
        height: box.height,
      });
    };
    update();
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    return () => {
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
    };
  }, [active, step, stepIndex]);

  useEffect(() => {
    if (!active) return undefined;
    function onKey(event) {
      if (event.key === "Escape") onSkip();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [active, onSkip]);

  if (!active || !step) return null;

  const last = stepIndex >= PRODUCT_TOUR_STEPS.length - 1;

  return (
    <div className="tour-overlay" role="presentation">
      <button type="button" className="tour-backdrop" aria-label="Skip tour" onClick={onSkip} />
      {rect ? (
        <span
          className="tour-spotlight"
          style={{
            top: Math.max(8, rect.top - 6),
            left: Math.max(8, rect.left - 6),
            width: rect.width + 12,
            height: rect.height + 12,
          }}
          aria-hidden="true"
        />
      ) : null}
      <div className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title">
        <p className="muted tour-progress">
          Step {stepIndex + 1} of {PRODUCT_TOUR_STEPS.length}
        </p>
        <h2 id="tour-title">{step.title}</h2>
        <p>{step.body}</p>
        <div className="actions">
          <button type="button" className="secondary" onClick={onSkip}>
            Skip tour
          </button>
          <button
            type="button"
            onClick={() => (last ? onFinish() : onStep(stepIndex + 1))}
          >
            {last ? "Done" : "Next"}
          </button>
        </div>
      </div>
    </div>
  );
}