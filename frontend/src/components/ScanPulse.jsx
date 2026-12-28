export function ScanPulse({ label = "Checking this document…" }) {
  return (
    <div className="scan-pulse" role="status">
      <div className="scan-pulse-gate" aria-hidden="true">
        <span className="scan-pulse-post" />
        <span className="scan-pulse-line" />
        <span className="scan-pulse-post" />
      </div>
      <p>{label}</p>
    </div>
  );
}
