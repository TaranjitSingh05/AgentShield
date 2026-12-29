import { nativeImage } from "electron";

/** 16×16 PNGs (solid status dots). */
const ICONS = {
  protected:
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAG0lEQVR42mPQqw36TwlmGDVg1IBRA4aNASQCAEI6/BAP9h7aAAAAAElFTkSuQmCC",
  attention:
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAG0lEQVR42mM42WL2nxLMMGrAqAGjBgwbA0gEAJ2wgh/jgEeTAAAAAElFTkSuQmCC",
  paused:
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAG0lEQVR42mPILmr4TwlmGDVg1IBRA4aNASQCAI21XB8LGKnSAAAAAElFTkSuQmCC",
  stopped:
    "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAG0lEQVR42mPYKSPznxLMMGrAqAGjBgwbA0gEAFu08BDyJshzAAAAAElFTkSuQmCC",
};

export function trayImageForStatus(key) {
  const token = ICONS[key] || ICONS.protected;
  return nativeImage.createFromDataURL(`data:image/png;base64,${token}`);
}

export function trayTooltipForStatus({ key, title, caption }) {
  const head = title || "AgentShield";
  const tail = caption ? ` — ${caption}` : "";
  return `${head}${tail}`;
}