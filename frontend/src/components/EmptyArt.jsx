export function EmptyArt({ kind = "generic" }) {
  return (
    <div className={`empty-art empty-art-${kind}`} aria-hidden="true">
      <svg viewBox="0 0 120 88">
        <rect className="art-paper" x="28" y="16" width="46" height="58" rx="5" />
        <path className="art-line" d="M38 32h26M38 42h20M38 52h22" />
        {kind === "quarantine" ? <rect className="art-badge" x="68" y="48" width="22" height="22" rx="3" /> : null}
        {kind === "folder" ? <path className="art-folder" d="M62 50h28v22H62zM62 50l6-8h10l4 8" /> : null}
        {kind !== "quarantine" && kind !== "folder" ? (
          <>
            <circle className="art-badge" cx="78" cy="58" r="12" />
            <path className="art-glyph" d="M73 58.5 76.5 62 84 54" />
          </>
        ) : null}
      </svg>
    </div>
  );
}
