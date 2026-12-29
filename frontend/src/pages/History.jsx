import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge } from "../domain/desktop.js";
import { activityDetail } from "../domain/explain.js";
import { mcpActivitySummary, mcpSourceHeading, mcpWhatToDoNow } from "../domain/mcpActivity.js";
import { mcpRowAsShareDetail } from "../domain/mcpShare.js";
import { asText, formatWhen, normalizeList } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { DecisionMark } from "../components/DecisionMark.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { Icon } from "../components/Icon.jsx";
import { ResultCard } from "../components/ResultCard.jsx";
import { ShareActions } from "../components/ShareActions.jsx";

const FILTERS = [
  { id: "", label: "All" },
  { id: "block", label: "Blocked" },
  { id: "flag", label: "Needs review" },
  { id: "allow", label: "Allowed" },
];

const PAGE_SIZE = 20;

export function History() {
  const version = useSessionVersion();
  const [decision, setDecision] = useState("");
  const [q, setQ] = useState("");
  const [appliedQ, setAppliedQ] = useState("");
  const [page, setPage] = useState(0);
  const [openId, setOpenId] = useState("");
  const [mcpScans, setMcpScans] = useState([]);
  const bridge = desktopBridge();

  useEffect(() => {
    if (!bridge) return undefined;
    let active = true;
    const refresh = () => {
      bridge.getServiceStatus().then((status) => {
        if (!active) return;
        const rows = status?.mcp?.recentScans;
        setMcpScans(Array.isArray(rows) ? rows.slice().reverse() : []);
      });
    };
    refresh();
    const timer = window.setInterval(refresh, 8000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [bridge]);
  const query = { decision, q: appliedQ, limit: PAGE_SIZE, offset: page * PAGE_SIZE };
  const state = useAsync(async () => {
    const list = normalizeList(await api.listResults(query));
    const details = await Promise.all(
      list.results.map((row) => api.result(asText(row.id)).catch(() => null)),
    );
    return {
      total: list.total,
      results: list.results.map((row, index) => ({ ...row, detail: details[index] })),
    };
  }, [version, page, decision, appliedQ]);
  const detail = useAsync(() => (openId ? api.result(openId) : Promise.resolve(null)), [openId, version]);
  const total = state.data ? state.data.total : 0;
  const start = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const end = Math.min(total, (page + 1) * PAGE_SIZE);

  function applySearch(event) {
    event.preventDefault();
    setPage(0);
    setAppliedQ(q);
  }

  return (
    <>
      <header className="page-head">
        <p className="kicker">History</p>
        <h1>Activity</h1>
        <p className="lede wide">Everything AgentShield has checked on this PC, in plain language.</p>
      </header>
      <div className="filter-pills" role="tablist" aria-label="Filter by outcome">
        {FILTERS.map((item) => (
          <button
            key={item.id || "all"}
            type="button"
            role="tab"
            aria-selected={decision === item.id}
            className={decision === item.id ? "pill active" : "pill"}
            onClick={() => {
              setDecision(item.id);
              setPage(0);
              setOpenId("");
            }}
          >
            {item.label}
          </button>
        ))}
      </div>
      <form className="search-row" onSubmit={applySearch}>
        <label>
          Search
          <input
            value={q}
            onChange={(event) => setQ(event.target.value)}
            placeholder="File name"
            maxLength={200}
          />
        </label>
        <button type="submit">Search</button>
      </form>
      {mcpScans.length ? (
        <section className="panel">
          <h2>AI tool checks (MCP guard)</h2>
          <p className="muted">Recent scans from Cursor or Claude Desktop, grouped by source.</p>
          <ol className="timeline">
            {mcpScans.map((row) => (
              <li key={`${row.timestamp}:${row.tool}:${row.sourceLabel}`}>
                <span className="timeline-copy">
                  <span className="muted">{mcpSourceHeading(row.sourceType)}</span>
                  <strong>{mcpActivitySummary(row)}</strong>
                  <span className="muted mcp-next-step">
                    <strong>What to do now:</strong> {mcpWhatToDoNow(row)}
                  </span>
                  <ShareActions detail={mcpRowAsShareDetail(row)} />
                  <span className="muted">{formatWhen(row.timestamp)}</span>
                </span>
              </li>
            ))}
          </ol>
        </section>
      ) : null}
      <ErrorNote error={state.error} />
      {state.loading ? <p role="status">Loading activity…</p> : null}
      {state.data && state.data.results.length === 0 ? (
        <EmptyState
          title="Nothing in this list"
          body="Check a file or paste text on Home. Blocked, needs-review, and allowed checks will show up here."
          action={<a className="button" href="#/scan">Check a file</a>}
        />
      ) : null}
      {state.data && state.data.results.length ? (
        <section>
          <p className="muted">
            Showing {start}–{end} of {total}
          </p>
          <ol className="timeline expand-timeline">
            {state.data.results.map((row) => {
              const id = asText(row.id);
              const open = openId === id;
              return (
                <li key={id} className={`expand-row ${open ? "is-open" : ""}`}>
                  <button
                    type="button"
                    className="expand-toggle"
                    aria-expanded={open}
                    onClick={() => setOpenId(open ? "" : id)}
                  >
                    <span className="timeline-icon" aria-hidden="true">
                      <Icon name={row.status === "failed" ? "alert" : row.decision === "block" ? "block" : row.decision === "flag" ? "alert" : "check"} />
                    </span>
                    <DecisionMark decision={row.decision} status={row.status} />
                    <span className="expand-copy">
                      <strong>{activityDetail(row, row.detail)}</strong>
                      <span className="muted">{formatWhen(row.created_at)}</span>
                    </span>
                  </button>
                  <div className={`expand-body ${open ? "open" : ""}`}>
                    <div>
                      {open && detail.loading ? <p role="status">Loading this result…</p> : null}
                      {open ? <ErrorNote error={detail.error} /> : null}
                      {open && detail.data ? (
                        <>
                          <ResultCard report={detail.data} />
                          <p>
                            <a href={`#/report/${encodeURIComponent(id)}`}>Open as its own page</a>
                          </p>
                        </>
                      ) : open ? (
                        <ShareActions detail={row} />
                      ) : null}
                    </div>
                  </div>
                </li>
              );
            })}
          </ol>
          <div className="actions">
            <button type="button" className="secondary" disabled={page === 0} onClick={() => setPage((current) => current - 1)}>
              Previous
            </button>
            <button
              type="button"
              className="secondary"
              disabled={end >= total}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </button>
          </div>
        </section>
      ) : null}
    </>
  );
}
