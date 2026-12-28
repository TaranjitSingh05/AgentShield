import { useState } from "react";
import { api } from "../domain/api.js";
import { strategyLabel } from "../domain/labels.js";
import { normalizeList, strategyOptions } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { ScanTable } from "../components/ScanTable.jsx";

const EMPTY = { decision: "", status: "", source_type: "", strategy: "", q: "" };
const PAGE_SIZE = 20;

export function History() {
  const version = useSessionVersion();
  const meta = useAsync(() => api.meta(), [version]);
  const [draft, setDraft] = useState(EMPTY);
  const [applied, setApplied] = useState(EMPTY);
  const [page, setPage] = useState(0);
  const query = { ...applied, limit: PAGE_SIZE, offset: page * PAGE_SIZE };
  const state = useAsync(() => api.listResults(query).then(normalizeList), [version, page, applied.decision, applied.status, applied.source_type, applied.strategy, applied.q]);
  const options = strategyOptions(meta.data);
  const total = state.data ? state.data.total : 0;
  const start = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const end = Math.min(total, (page + 1) * PAGE_SIZE);

  function update(name, value) {
    setDraft((current) => ({ ...current, [name]: value }));
  }

  function onSubmit(event) {
    event.preventDefault();
    setPage(0);
    setApplied(draft);
  }

  function clearFilters() {
    setDraft(EMPTY);
    setApplied(EMPTY);
    setPage(0);
  }

  return (
    <>
      <h1>Scan history</h1>
      <p className="lede">Filter stored scans by decision, status, source, strategy, file name, or scan id.</p>
      <form className="filters panel" onSubmit={onSubmit}>
        <label>
          Decision
          <select value={draft.decision} onChange={(event) => update("decision", event.target.value)}>
            <option value="">Any</option>
            <option value="allow">Allowed</option>
            <option value="flag">Flagged</option>
            <option value="block">Blocked</option>
          </select>
        </label>
        <label>
          Status
          <select value={draft.status} onChange={(event) => update("status", event.target.value)}>
            <option value="">Any</option>
            <option value="ok">OK</option>
            <option value="failed">Failed</option>
          </select>
        </label>
        <label>
          Source
          <select value={draft.source_type} onChange={(event) => update("source_type", event.target.value)}>
            <option value="">Any</option>
            <option value="text">Text</option>
            <option value="file">File</option>
            <option value="watcher">Watcher</option>
          </select>
        </label>
        <label>
          Strategy
          <select value={draft.strategy} onChange={(event) => update("strategy", event.target.value)}>
            <option value="">Any</option>
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label || strategyLabel(option.value)}
              </option>
            ))}
          </select>
        </label>
        <label className="span-2">
          Search
          <input
            value={draft.q}
            onChange={(event) => update("q", event.target.value)}
            placeholder="File name or scan id"
            maxLength={200}
          />
        </label>
        <div className="actions span-2">
          <button type="submit">Apply filters</button>
          <button type="button" className="secondary" onClick={clearFilters}>
            Clear filters
          </button>
        </div>
      </form>
      <ErrorNote error={state.error} />
      {state.loading ? <p role="status">Loading scan history…</p> : null}
      {state.data ? (
        <section className="panel">
          <p className="muted">
            Showing {start}–{end} of {total}
          </p>
          <ScanTable rows={state.data.results} />
          <div className="actions">
            <button type="button" className="secondary" disabled={page === 0} onClick={() => setPage((current) => current - 1)}>
              Previous page
            </button>
            <button
              type="button"
              className="secondary"
              disabled={end >= total}
              onClick={() => setPage((current) => current + 1)}
            >
              Next page
            </button>
          </div>
        </section>
      ) : null}
    </>
  );
}
