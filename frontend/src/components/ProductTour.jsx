import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  PRODUCT_TOUR_STEPS,
  computeSpotlightRect,
  placeTourTooltip,
} from "../domain/tour.js";

function TourShade({ rect, onSkip }) {
  if (!rect) {
    return <button type="button" className="tour-shade tour-shade-full" aria-label="Skip tour" onClick={onSkip} />;
  }
  const { top, left, width, height } = rect;
  const bottom = top + height;
  const right = left + width;
  return (
    <>
      <button type="button" className="tour-shade" style={{ top: 0, left: 0, right: 0, height: top }} aria-label="Skip tour" onClick={onSkip} />
      <button
        type="button"
        className="tour-shade"
        style={{ top: bottom, left: 0, right: 0, bottom: 0 }}
        aria-label="Skip tour"
        onClick={onSkip}
      />
      <button type="button" className="tour-shade" style={{ top, left: 0, width: left, height }} aria-label="Skip tour" onClick={onSkip} />
      <button
        type="button"
        className="tour-shade"
        style={{ top, left: right, right: 0, height }}
        aria-label="Skip tour"
        onClick={onSkip}
      />
    </>
  );
}

export function ProductTour({ active, stepIndex, onStep, onSkip, onFinish }) {
  const step = PRODUCT_TOUR_STEPS[stepIndex];
  const [rect, setRect] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ top: 24, left: 24, placement: "bottom" });
  const dialogRef = useRef(null);
  const returnFocusRef = useRef(null);
  const reducedMotion =
    typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  useLayoutEffect(() => {
    if (!active || !step) {
      setRect(null);
      return undefined;
    }
    if (step.routeHash && window.location.hash !== step.routeHash) {
      window.location.hash = step.routeHash;
    }
    const node = document.querySelector(step.target);
    if (!node) {
      setRect(null);
      return undefined;
    }
    node.scrollIntoView({ block: "nearest", behavior: reducedMotion ? "auto" : "smooth" });
    const update = () => {
      const box = node.getBoundingClientRect();
      setRect(computeSpotlightRect(box));
    };
    update();
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    return () => {
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
    };
  }, [active, step, stepIndex, reducedMotion]);

  useLayoutEffect(() => {
    if (!active || !dialogRef.current) return undefined;
    const dialog = dialogRef.current;
    function reposition() {
      const viewport = { width: window.innerWidth, height: window.innerHeight };
      const tooltipBox = dialog.getBoundingClientRect();
      if (rect) {
        const pos = placeTourTooltip(
          rect,
          { width: tooltipBox.width, height: tooltipBox.height },
          viewport,
        );
        setTooltipPos(pos);
      } else {
        setTooltipPos({
          placement: "bottom",
          top: Math.max(24, (viewport.height - tooltipBox.height) / 2),
          left: Math.max(24, (viewport.width - tooltipBox.width) / 2),
        });
      }
    }
    reposition();
    const observer = new ResizeObserver(reposition);
    observer.observe(dialog);
    return () => observer.disconnect();
  }, [active, rect, stepIndex, step]);

  useEffect(() => {
    if (!active) return undefined;
    returnFocusRef.current = document.activeElement;
    const timer = window.setTimeout(() => {
      dialogRef.current?.focus();
    }, 0);

    function onKey(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        onSkip();
        return;
      }
      if (event.key !== "Tab" || !dialogRef.current) return;
      const focusable = dialogRef.current.querySelectorAll(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
      const previous = returnFocusRef.current;
      if (previous && typeof previous.focus === "function") previous.focus();
    };
  }, [active, onSkip, stepIndex]);

  if (!active || !step) return null;

  const last = stepIndex >= PRODUCT_TOUR_STEPS.length - 1;

  return (
    <div className="tour-overlay" role="presentation">
      <TourShade rect={rect} onSkip={onSkip} />
      {rect ? (
        <span
          className="tour-spotlight"
          style={{
            top: rect.top,
            left: rect.left,
            width: rect.width,
            height: rect.height,
          }}
          aria-hidden="true"
        />
      ) : null}
      <div
        ref={dialogRef}
        className={`tour-card tour-card-${tooltipPos.placement}`}
        style={{ top: tooltipPos.top, left: tooltipPos.left }}
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        tabIndex={-1}
        onMouseDown={(event) => event.stopPropagation()}
        onClick={(event) => event.stopPropagation()}
      >
        <p className="muted tour-progress">
          Step {stepIndex + 1} of {PRODUCT_TOUR_STEPS.length}
        </p>
        <h2 id="tour-title">{step.title}</h2>
        <p>{step.body}</p>
        <div className="tour-actions">
          {stepIndex > 0 ? (
            <button type="button" className="secondary" onClick={() => onStep(stepIndex - 1)}>
              Back
            </button>
          ) : null}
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