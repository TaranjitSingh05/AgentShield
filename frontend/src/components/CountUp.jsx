import { useEffect, useState } from "react";

export function CountUp({ value, duration = 700 }) {
  const target = typeof value === "number" && Number.isFinite(value) ? Math.max(0, Math.round(value)) : 0;
  const [shown, setShown] = useState(target);

  useEffect(() => {
    const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || duration <= 0) {
      setShown(target);
      return undefined;
    }
    let frame = 0;
    const start = performance.now();
    const from = 0;
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - t) * (1 - t);
      setShown(Math.round(from + (target - from) * eased));
      if (t < 1) frame = window.requestAnimationFrame(tick);
    };
    frame = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frame);
  }, [target, duration]);

  return <span className="count-up">{shown}</span>;
}
