import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge } from "../domain/desktop.js";
import { activityDetail, homeStatus } from "../domain/explain.js";
import { rememberScan } from "../domain/previews.js";
import { openRoute } from "../domain/route.js";
import { describeSession } from "../domain/session.js";
import { asText, normalizeList, normalizeStats } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { DecisionMark } from "../components/DecisionMark.jsx";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { DropZone } from "../components/DropZone.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { ResultCard } from "../components/ResultCard.jsx";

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
  const health = useAsync(() => api.health(), [version, reload]);
  const statsState = useAsync(() => api.stats().then(normalizeStats), [version, reload]);
  const recent = useAsync(hydrateRecent, [version, reload]);
  const watcher = useAsync(() => api.watcherStatus(), [version, reload]);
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

  const status = homeStatus({
    health: health.data,
    healthError: health.error,
    services,
    watcher: watcher.data,
    flaggedCount: watcher.data?.flagged_count,
    quarantineCount: watcher.data?.quarantine_count,
  });

  const actions = actionItems({ watcher: watcher.data, services, bridge });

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
      <h1>Home</h1>
      <p className="lede">A quick look at whether you are protected, and what to do next.</p>
      <ErrorNote error={health.error} />
      <div className="home-grid">
      <section className={`status-card status-${status.key}`} aria-live="polite">
        <p className="kicker">Status</p>
        <h2>{status.title}</h2>
        <p>{status.reason}</p>
        {status.actionKind === "retry" ? (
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
      </section>

      <section className="panel home-check">
        <h2>Check a file or text</h2>
        <ErrorNote error={scanError} />
        {busy ? <p role="status">Checking… this can take a few seconds.</p> : null}
        <DropZone onFile={runFile} disabled={busy}>
          <p className="drop-label">Drop a file here</p>
          <p className="muted">PDF, Word, or a .txt file.</p>
          <label className="file-button">
            Choose a file
            <input
              type="file"
              accept=".txt,.text,.pdf,.docx"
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

      <section className="panel home-recent">
        <h2>Recent activity</h2>
        <ErrorNote error={recent.error} />
        {recent.loading ? <p role="status">Loading recent checks…</p> : null}
        {recent.data && recent.data.results.length === 0 ? (
          <EmptyState
            title="No checks yet"
            body="Drop a file or paste text in Check a file. AgentShield will tell you if it should reach your assistant."
          />
        ) : null}
        {recent.data && recent.data.results.length ? (
          <ul className="activity-list">
            {recent.data.results.map((row) => (
              <li key={row.id}>
                <a href={`#/report/${encodeURIComponent(row.id)}`}>
                  <DecisionMark decision={row.decision} status={row.status} />
                  <span>{activityDetail(row, row.detail)}</span>
                </a>
              </li>
            ))}
          </ul>
        ) : null}
      </section>
      </div>
      <Disclaimer text={disclaimer} />
    </>
  );
}

async function hydrateRecent() {
  const list = normalizeList(await api.listResults({ limit: 5 }));
  const details = await Promise.all(
    list.results.map((row) =>
      api.result(asText(row.id)).catch(() => null),
    ),
  );
  return {
    total: list.total,
    results: list.results.map((row, index) => ({ ...row, detail: details[index] })),
  };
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

function actionItems({ watcher, services, bridge }) {
  const items = [];
  const held = Number(watcher && watcher.quarantine_count) || 0;
  const flagged = Number(watcher && watcher.flagged_count) || 0;
  if (flagged > 0) {
    items.push({
      href: "#/watched",
      label: flagged === 1 ? "Also: 1 file still needs a look" : `Also: ${flagged} files still need a look`,
    });
  }
  if (held === 0 && flagged === 0 && bridge && services && !services.mcp?.lastConnectedAt) {
    items.push({
      href: "#/connect",
      label: "Connect Cursor or Claude Desktop",
    });
  }
  return items.slice(0, 2);
}
