import { useId, useState } from "react";

export function DetailsToggle({ title = "Show details", children }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  return (
    <div className="details">
      <button
        type="button"
        className="details-toggle"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
      >
        {open ? "Hide details" : title}
      </button>
      {open ? (
        <div id={panelId} className="details-panel">
          {children}
        </div>
      ) : null}
    </div>
  );
}
