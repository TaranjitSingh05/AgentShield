export function DecisionArt({ decision, status }) {
  const tone = status === "failed" ? "block" : decision === "flag" || decision === "block" ? decision : "allow";
  return (
    <div className={`decision-art decision-art-${tone}`} aria-hidden="true">
      <svg viewBox="0 0 88 88">
        <rect className="art-paper" x="18" y="14" width="40" height="52" rx="4" />
        <path className="art-line" d="M26 28h24M26 38h18M26 48h20" />
        {tone === "allow" ? <circle className="art-badge" cx="62" cy="58" r="14" /> : null}
        {tone === "flag" ? <rect className="art-badge" x="50" y="46" width="22" height="22" transform="rotate(45 61 57)" /> : null}
        {tone === "block" ? <rect className="art-badge" x="50" y="46" width="24" height="24" rx="3" /> : null}
        {tone === "allow" ? <path className="art-glyph" d="M55 58.5 59.5 63 70 52" /> : null}
        {tone === "flag" ? <path className="art-glyph" d="M61 51v8m0 4h.01" /> : null}
        {tone === "block" ? <path className="art-glyph" d="M56 52.5 68 64.5M68 52.5 56 64.5" /> : null}
      </svg>
    </div>
  );
}
