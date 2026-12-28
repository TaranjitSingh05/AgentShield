import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge } from "../domain/desktop.js";
import { normalizeList, normalizeStats } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Badge } from "../components/Badge.jsx";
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

function serviceTone(status) {
  if (status === "running" || status === "ready") return "ok";
  if (status === "checking") return "failed";
  if (status === "error") return "critical";
  return "failed";
}

function formatUtcTimestamp(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function Overview() {
  const version = useSessionVersion();
  const bridge = desktopBridge();
  const [services, setServices] = useState(null);
  const health = useAsync(() => api.health(), [version]);
  const statsState = useAsync(() => api.stats().then(normalizeStats), [version]);
  const recent = useAsync(() => api.listResults({ limit: 5 }).then(normalizeList), [version]);
  const watcher = useAsync(() => api.watcherStatus(), [version]);
  const disclaimer = statsState.data?.disclaimer || health.data?.disclaimer || "";

  useEffect(() => {
    if (!bridge) return undefined;
    let active = true;
    const refresh = () => {
      bridge.getServiceStatus().then((status) => {
        if (active) setServices(status);
      });
    };
    refresh();
    const timer = window.setInterval(refresh, 4000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [bridge]);

  return (
    <>
      <h1>Overview</h1>
      <p className="lede">
        Counts and recent scans come from the AgentShield API. The dashboard does not decide whether a document is safe.
      </p>
      {health.data ? <p>API status: {health.data.status === "ok" ? "OK" : health.data.status}</p> : null}
      {services ? (
        <section className="panel services" aria-label="Local services">
          <h2>Desktop services</h2>
          <ul className="service-list">
            <li>
              <span>Scan API (backend)</span>
              <Badge tone={serviceTone(services.backend?.status)}>{services.backend?.status || "unknown"}</Badge>
              {services.backend?.detail ? <span className="muted">{services.backend.detail}</span> : null}
            </li>
            <li>
              <span>MCP guard</span>
              <Badge tone={serviceTone(services.mcp?.status)}>{services.mcp?.status || "unknown"}</Badge>
              {services.mcp?.detail ? <span className="muted">{services.mcp.detail}</span> : null}
            </li>
            <li>
              <span>Folder watcher</span>
              <Badge tone={serviceTone(watcher.data?.running ? "running" : "stopped")}>
                {watcher.data?.running ? "running" : "stopped"}
              </Badge>
              <span className="muted">
                {watcher.data
                  ? `${watcher.data.folder_count} folder(s), ${watcher.data.flagged_count} flagged, ${watcher.data.quarantine_count} quarantined`
                  : ""}
              </span>
            </li>
          </ul>
          {services.mcp?.lastConnectedAt ? (
            <p className="muted">
              Last MCP activity: {formatUtcTimestamp(services.mcp.lastConnectedAt)} (session start or last scanned tool call)
            </p>
          ) : (
            <p className="muted">No MCP session recorded yet. Connect Cursor or Claude Desktop and use a guard tool.</p>
          )}
          {services.mcp?.recentScans?.length ? (
            <div className="panel" style={{ marginTop: 12 }}>
              <h3>Recent MCP scans</h3>
              <table>
                <thead>
                  <tr>
                    <th>Time (UTC)</th>
                    <th>Tool</th>
                    <th>Target</th>
                    <th>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {[...services.mcp.recentScans].reverse().map((row) => (
                    <tr key={`${row.timestamp}-${row.tool}-${row.fileName}`}>
                      <td>{row.timestamp}</td>
                      <td>{row.tool}</td>
                      <td>{row.fileName}</td>
                      <td>{row.decision}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </section>
      ) : null}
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
        <h2>Folder watcher</h2>
        <ErrorNote error={watcher.error} />
        {watcher.loading ? <p role="status">Loading watcher status…</p> : null}
        {watcher.data ? (
          <p>
            The watcher is {watcher.data.running ? "running" : "not looping right now"} with {watcher.data.folder_count}{" "}
            enabled folder(s). Open <a href="#/watched">Watched folders</a> or <a href="#/quarantine">Quarantine</a>.
            Watcher scans also appear in <a href="#/history">scan history</a> with source Watcher.
          </p>
        ) : null}
      </section>
      <section className="panel">
        <h2>Recent scans</h2>
        <ErrorNote error={recent.error} />
        {recent.loading ? <p role="status">Loading recent scans…</p> : null}
        {recent.data ? <ScanTable rows={recent.data.results} /> : null}
      </section>
    </>
  );
}
