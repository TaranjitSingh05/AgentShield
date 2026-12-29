import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge } from "../domain/desktop.js";
import { activityDetail, homeStatus } from "../domain/explain.js";
import { mcpActivitySummary, mcpSourceHeading } from "../domain/mcpActivity.js";
import { scansByDay, threatTypeCounts } from "../domain/homeCharts.js";
import { rememberScan } from "../domain/previews.js";
import { describeSession } from "../domain/session.js";
import { asText, formatWhen, normalizeList, normalizeStats } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { CountUp } from "../components/CountUp.jsx";
import { DecisionMark } from "../components/DecisionMark.jsx";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { DropZone } from "../components/DropZone.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { OutcomeDonut, SparkChart, ThreatList } from "../components/HomeCharts.jsx";
import { Icon } from "../components/Icon.jsx";
import { ProtectionGate } from "../components/ProtectionGate.jsx";
import { ResultCard } from "../components/ResultCard.jsx";
import { ProtectionPauseControl } from "../components/ProtectionPauseControl.jsx";
import { ScanPulse } from "../components/ScanPulse.jsx";

export function Overview() {
  const version = useSessionVersion();
  const bridge = desktopBridge();
  const [services, setServices] = useState(null);
  const [reload, setReload] = useState(0);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [scanError, setScanError] = useState(null);
  const [lastResult, setLastResult] = useState(null);
  const [lastPreview, setLastPreview] = useState("");
  const [pauseSummary, setPauseSummary] = useState(null);
  const [pauseBusy, setPauseBusy] = useState(false);
  const health = useAsync(() => api.health(), [version, reload]);
  const statsState = useAsync(() => api.stats().then(normalizeStats), [version, reload]);
  const recent = useAsync(hydrateHome, [version, reload]);
  const watcher = useAsync(() => api.watcherStatus(), [version, reload]);
  const attention = useAsync(() => api.attention(), [version, reload]);
  const disclaimer = statsState.data?.disclaimer || health.data?.disclaimer || attention.data?.disclaimer || "";

  useEffect(() => {
    if (!bridge) return undefined;
    let active = true;
    const refresh = () => {
      Promise.all([
        bridge.getServiceStatus(),
        bridge.getProtectionPause().catch(() => null),
      ]).then(([servicesStatus, pause]) => {
        if (!active) return;
        setServices(servicesStatus);
        if (pause?.summary) setPauseSummary(pause.summary);
      });
    };
    refresh();
    const timer = window.setInterval(refresh, 4000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [bridge]);

  const status = homeStatus({
    health: health.data,
    healthError: health.error,
    services,
    watcher: watcher.data,
    items: attention.data ? attention.data.items : undefined,
    flaggedCount: watcher.data?.flagged_count,
    quarantineCount: watcher.data?.quarantine_count,
    protectionPaused: Boolean(pauseSummary?.paused),
    protectionPauseCaption: pauseSummary?.caption || "",
  });

  async function pauseProtection(preset) {
    if (!bridge) return;
    setPauseBusy(true);
    try {
      const result = await bridge.setProtectionPause(preset);
      if (result?.summary) setPauseSummary(result.summary);
    } finally {
      setPauseBusy(false);
    }
  }

  async function resumeProtection() {
    if (!bridge) return;
    setPauseBusy(true);
    try {
      const result = await bridge.resumeProtection();
      if (result?.summary) setPauseSummary(result.summary);
    } finally {
      setPauseBusy(false);
    }
  }

  const actions = actionItems({ services, bridge, items: status.items });
  const stats = statsState.data;
  const pending = Array.isArray(status.items) ? status.items.length : 0;
  const keyNumber = status.key === "attention" || status.key === "stopped" ? pending : stats ? stats.scans : 0;
  const keyLabel =
    status.key === "stopped"
      ? "service problem"
      : status.key === "attention"
        ? pending === 1
          ? "item to review"
          : "items to review"
        : stats && stats.scans === 1
          ? "document checked"
          : "documents checked";

  async function runText(event) {
    event.preventDefault();
    await runScan(() => api.scanText(text, describeSession().strategy), text);
  }

  async function runFile(file) {
    const preview = await filePreview(file);
    await runScan(() => api.scanFile(file, describeSession().strategy), preview);
  }

  async function runScan(work, preview) {
    setBusy(true);
    setScanError(null);
    try {
      const result = await work();
      rememberScan(asText(result.id), preview);
      setLastResult(result);
      setLastPreview(preview || "");
    } catch (error) {
      setScanError(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <header className="page-head">
        <p className="kicker">Checkpoint</p>
        <h1>Home</h1>
        <p className="lede wide">A quick look at whether you are protected, and what to do next.</p>
      </header>
      <ErrorNote error={health.error} />
      {bridge ? (
        <ProtectionPauseControl
          summary={pauseSummary}
          busy={pauseBusy}
          onPause={pauseProtection}
          onResume={resumeProtection}
        />
      ) : null}
      <div className="home-grid">
        <section className={`status-card status-${status.key} home-hero`} aria-live="polite">
          <ProtectionGate state={status.key} />
          <div className="hero-copy">
            <p className="kicker">Protection status</p>
            <h2>{status.title}</h2>
            <p className="hero-number">
              <CountUp value={keyNumber} />
              <span>{keyLabel}</span>
            </p>
            <p>{status.reason}</p>
            {status.actionKind === "resume_protection" ? (
              <button type="button" onClick={resumeProtection} disabled={pauseBusy}>
                {pauseBusy ? "Turning on…" : status.actionLabel}
              </button>
            ) : status.actionKind === "retry" ? (
              <button type="button" onClick={() => setReload((value) => value + 1)}>
                {status.actionLabel}
              </button>
            ) : (
              <a className="button" href={status.actionHref}>
                {status.actionLabel}
              </a>
            )}
            {actions.length ? (
              <ul className="action-list">
                {actions.map((item) => (
                  <li key={item.href}>
                    <a href={item.href}>{item.label}</a>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        </section>

        <section className="panel home-spark">
          <div className="card-head">
            <Icon name="spark" />
            <h2>Checks over time</h2>
          </div>
          <p className="muted card-note">How many documents were checked each day this week.</p>
          {recent.data ? <SparkChart series={recent.data.byDay} /> : <p role="status">Loading checks…</p>}
        </section>

        <section className="panel home-donut">
          <div className="card-head">
            <Icon name="chart" />
            <h2>Outcomes</h2>
          </div>
          <p className="muted card-note">Allowed, needs review, and blocked so far.</p>
          {stats ? <OutcomeDonut stats={stats} /> : <p role="status">Loading outcomes…</p>}
        </section>

        <section className="panel home-threats">
          <div className="card-head">
            <Icon name="threat" />
            <h2>Most common threat types</h2>
          </div>
          <p className="muted card-note">What stood out in recent checks, in plain words.</p>
          {recent.data ? <ThreatList rows={recent.data.threats} /> : <p role="status">Loading threat types…</p>}
        </section>

        <section className="panel home-recent">
          <div className="card-head">
            <Icon name="activity" />
            <h2>Recent activity</h2>
          </div>
          <ErrorNote error={recent.error} />
          {recent.loading ? <p role="status">Loading recent checks…</p> : null}
          {recent.data && recent.data.results.length === 0 ? (
            <EmptyState
              title="No checks yet"
              body="Drop a file or paste text in Check a file. AgentShield will tell you if it should reach your assistant."
              action={<a className="button" href="#/scan">Check a file</a>}
            />
          ) : null}
          {services?.mcp?.recentScans?.length ? (
            <ol className="timeline mcp-timeline">
              {services.mcp.recentScans
                .slice()
                .reverse()
                .slice(0, 3)
                .map((row) => (
                  <li key={`mcp-${row.timestamp}-${row.tool}`}>
                    <span className="timeline-icon" aria-hidden="true">
                      <Icon name="connect" />
                    </span>
                    <span className="timeline-copy">
                      <span className="muted">{mcpSourceHeading(row.sourceType)}</span>
                      <span>{mcpActivitySummary(row)}</span>
                      <span className="muted">{formatWhen(row.timestamp)}</span>
                    </span>
                  </li>
                ))}
            </ol>
          ) : null}
          {recent.data && recent.data.results.length ? (
            <ol className="timeline">
              {recent.data.results.map((row) => (
                <li key={row.id}>
                  <a href={`#/report/${encodeURIComponent(row.id)}`}>
                    <span className="timeline-icon" aria-hidden="true">
                      <Icon name={iconFor(row)} />
                    </span>
                    <DecisionMark decision={row.decision} status={row.status} />
                    <span className="timeline-copy">
                      <span>{activityDetail(row, row.detail)}</span>
                      <span className="muted">{formatWhen(row.created_at)}</span>
                    </span>
                  </a>
                </li>
              ))}
            </ol>
          ) : null}
        </section>

        <section className="panel home-check">
          <div className="card-head">
            <Icon name="scan" />
            <h2>Check a file or text</h2>
          </div>
          <ErrorNote error={scanError} />
          {busy ? <ScanPulse /> : null}
          <DropZone onFile={runFile} disabled={busy}>
            <p className="drop-label">Drop a file here</p>
            <p className="muted">PDF, Office, HTML, Markdown, email, CSV, JSON, RTF, or text.</p>
            <label className="file-button">
              Choose a file
              <input
                type="file"
                accept=".txt,.text,.pdf,.docx,.html,.htm,.md,.markdown,.eml,.xlsx,.csv,.pptx,.rtf,.json"
                disabled={busy}
                onChange={(event) => {
                  const file = event.target.files && event.target.files[0];
                  if (file) runFile(file);
                }}
              />
            </label>
          </DropZone>
          <form onSubmit={runText}>
            <label>
              Paste text
              <textarea
                value={text}
                onChange={(event) => setText(event.target.value)}
                spellCheck={false}
                placeholder="Paste text you were about to send to an assistant"
              />
            </label>
            <div className="actions">
              <button type="submit" disabled={busy || !text.trim()}>
                Check this text
              </button>
            </div>
          </form>
          {lastResult ? <ResultCard report={lastResult} preview={lastPreview} /> : null}
        </section>
      </div>
      <Disclaimer text={disclaimer} />
    </>
  );
}

async function hydrateHome() {
  const list = normalizeList(await api.listResults({ limit: 50 }));
  const recentRows = list.results.slice(0, 5);
  const threatRows = list.results.filter((row) => row.decision === "block" || row.decision === "flag").slice(0, 12);
  const needed = uniqueById([...recentRows, ...threatRows]);
  const details = await Promise.all(needed.map((row) => api.result(asText(row.id)).catch(() => null)));
  const byId = new Map(needed.map((row, index) => [asText(row.id), details[index]]));
  return {
    total: list.total,
    byDay: scansByDay(list.results, 7),
    threats: threatTypeCounts(details.filter(Boolean)),
    results: recentRows.map((row) => ({ ...row, detail: byId.get(asText(row.id)) || null })),
  };
}

function uniqueById(rows) {
  const seen = new Set();
  const next = [];
  for (const row of rows) {
    const id = asText(row && row.id);
    if (!id || seen.has(id)) continue;
    seen.add(id);
    next.push(row);
  }
  return next;
}

function iconFor(row) {
  if (row && row.status === "failed") return "alert";
  if (row && row.decision === "block") return "block";
  if (row && row.decision === "flag") return "alert";
  return "check";
}

async function filePreview(file) {
  const name = file && file.name ? file.name.toLowerCase() : "";
  if (name.endsWith(".txt") || name.endsWith(".text")) {
    try {
      return await file.text();
    } catch {
      return "";
    }
  }
  return "";
}

function actionItems({ services, bridge, items }) {
  const extra = [];
  const list = Array.isArray(items) ? items : [];
  const flagged = list.filter((item) => item.kind === "flagged").length;
  const held = list.filter((item) => item.kind === "quarantine").length;
  if (flagged > 0 && held > 0) {
    extra.push({
      href: "#/watched",
      label: flagged === 1 ? "Also: 1 file still needs a look" : `Also: ${flagged} files still need a look`,
    });
  }
  if (list.length === 0 && bridge && services && !services.mcp?.lastConnectedAt) {
    extra.push({
      href: "#/connect",
      label: "Connect Cursor or Claude Desktop",
    });
  }
  return extra.slice(0, 2);
}
