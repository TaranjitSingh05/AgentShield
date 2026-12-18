import { api } from "../domain/api.js";
import { normalizeList, normalizeStats } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { ScanTable } from "../components/ScanTable.jsx";

const STATS = [
  ["scans", "Scans"],
  ["allowed", "Allowed"],
  ["flagged", "Flagged"],
  ["blocked", "Blocked"],
  ["failed", "Failed"],
];

export function Overview() {
  const version = useSessionVersion();
  const health = useAsync(() => api.health(), [version]);
  const statsState = useAsync(() => api.stats().then(normalizeStats), [version]);
  const recent = useAsync(() => api.listResults({ limit: 5 }).then(normalizeList), [version]);
  const disclaimer = statsState.data?.disclaimer || health.data?.disclaimer || "";

  return (
    <>
      <h1>Overview</h1>
      <p className="lede">
        Counts and recent scans come from the AgentShield API. The dashboard does not decide whether a document is safe.
      </p>
      {health.data ? <p>API status: {health.data.status === "ok" ? "OK" : health.data.status}</p> : null}
      <ErrorNote error={health.error} />
      <Disclaimer text={disclaimer} />
      <p className="muted">
        Failed counts stored scans whose status is failed. Allowed, flagged, and blocked follow the recorded decision, so a failed scan can also appear as blocked.
      </p>
      <ErrorNote error={statsState.error} />
      {statsState.loading ? <p role="status">Loading security statistics…</p> : null}
      {statsState.data ? (
        <section className="stats" aria-label="Security statistics">
          {STATS.map(([key, label]) => (
            <article className="stat" key={key} data-stat={key}>
              <p className="stat-label">{label}</p>
              <p className="stat-value">{statsState.data[key]}</p>
            </article>
          ))}
        </section>
      ) : null}
      <section className="panel">
        <h2>Recent scans</h2>
        <ErrorNote error={recent.error} />
        {recent.loading ? <p role="status">Loading recent scans…</p> : null}
        {recent.data ? <ScanTable rows={recent.data.results} /> : null}
      </section>
    </>
  );
}
