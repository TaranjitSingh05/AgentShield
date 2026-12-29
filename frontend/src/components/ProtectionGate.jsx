export function ProtectionGate({ state = "protected" }) {
  const tone =
    state === "paused"
      ? "paused"
      : state === "attention" || state === "stopped"
        ? state
        : "protected";
  return (
    <div className={`gate-visual gate-${tone}`} aria-hidden="true">
      <svg viewBox="0 0 180 180" className="gate-svg">
        <circle className="gate-ring gate-ring-outer" cx="90" cy="90" r="78" />
        <circle className="gate-ring gate-ring-inner" cx="90" cy="90" r="62" />
        <g className="gate-posts">
          <path d="M58 48v84" />
          <path d="M122 48v84" />
        </g>
        <rect className="gate-scan" x="88" y="46" width="4" height="88" rx="2" />
        <circle className="gate-mark gate-allow" cx="70" cy="90" r="5" />
        <rect className="gate-mark gate-flag" x="84" y="84" width="12" height="12" transform="rotate(45 90 90)" />
        <rect className="gate-mark gate-block" x="108" y="85" width="10" height="10" rx="1.5" />
      </svg>
    </div>
  );
}
