export function PauseBanner({ summary, busy, onResume }) {
  if (!summary?.paused) return null;
  return (
    <motionBanner
      className="pause-banner"
      role="status"
      aria-live="polite"
    >
      <p>
        <strong>Protection is paused.</strong> {summary.caption || "Turn protection back on when you are ready."}
      </p>
      <button type="button" onClick={onResume} disabled={busy}>
        {busy ? "Turning on…" : "Turn protection on"}
      </button>
    </motionBanner>
  );
}

function motionBanner(props) {
  return <div {...props} />;
}