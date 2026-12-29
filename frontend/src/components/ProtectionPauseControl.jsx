import { useState } from "react";

const PRESETS = [
  { id: "15m", label: "15 minutes" },
  { id: "1h", label: "1 hour" },
  { id: "manual", label: "Until I turn it on" },
];

export function ProtectionPauseControl({ summary, busy, onPause, onResume }) {
  const [open, setOpen] = useState(false);
  const paused = Boolean(summary?.paused);

  async function choosePreset(preset) {
    setOpen(false);
    await onPause(preset);
  }

  return (
    <section className="panel pause-control" data-tour="pause-control">
      <h2>Pause protection</h2>
      <p className="muted">
        Temporarily stop blocking, flagging, and holding files. Scans and logs continue. Detection is still not
        guaranteed when protection is on.
      </p>
      {paused ? (
        <motionBody className="pause-active">
          <p role="status">
            <strong>{summary.label || "Protection paused"}</strong> — {summary.caption}
          </p>
          <button type="button" onClick={onResume} disabled={busy}>
            {busy ? "Turning on…" : "Turn protection on"}
          </button>
        </motionBody>
      ) : (
        <div className="actions">
          <button type="button" className="secondary" onClick={() => setOpen((value) => !value)} disabled={busy}>
            Pause protection…
          </button>
          {open ? (
            <div className="pause-menu" role="menu">
              {PRESETS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="menuitem"
                  disabled={busy}
                  onClick={() => choosePreset(item.id)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}

function motionBody(props) {
  return <div {...props} />;
}