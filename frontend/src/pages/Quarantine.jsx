import { useState } from "react";
import { api } from "../domain/api.js";
import { asText, formatWhen } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";

export function Quarantine() {
  const version = useSessionVersion();
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState("");
  const [formError, setFormError] = useState("");
  const [note, setNote] = useState("");
  const status = useAsync(() => api.watcherStatus(), [version, reload]);
  const listed = useAsync(() => api.listQuarantine(), [version, reload]);
  const rows = Array.isArray(listed.data?.results) ? listed.data.results : [];

  async function restore(id) {
    setFormError("");
    setNote("");
    setBusy(id);
    try {
      const result = await api.restoreQuarantine(id);
      setNote(
        `Restored ${asText(result.filename) || "the file"} to ${asText(result.restored_path) || "its original folder"}. It will be checked again on the next watch cycle.`,
      );
      setReload((value) => value + 1);
    } catch (error) {
      setFormError(error.message || "The file could not be restored.");
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <header className="page-head">
        <p className="kicker">Held files</p>
        <h1>Quarantine</h1>
        <p className="lede wide">
          Held files stay on this PC. Restore puts one back in its folder. AgentShield never deletes files.
        </p>
      </header>
      <Disclaimer text={status.data?.disclaimer} />
      <ErrorNote error={status.error || listed.error} />
      {formError ? <p className="banner">{formError}</p> : null}
      {note ? <p role="status">{note}</p> : null}
      {listed.loading ? <p role="status">Loading held files…</p> : null}
      {rows.length === 0 && !listed.loading ? (
        <EmptyState
          kind="quarantine"
          title="Nothing is being held"
          body="When AgentShield blocks a watched file, it moves a copy here. You can restore it if you still need it."
          action={<a className="button" href="#/watched">Open watched folders</a>}
        />
      ) : null}
      <ul className="simple-list">
        {rows.map((row) => (
          <li key={row.id} className="simple-item">
            <div>
              <p className="item-title">{asText(row.filename) || "File"}</p>
              <p className="muted">{asText(row.reason) || "Held after a block or a failed check."}</p>
              <p className="muted">
                {formatWhen(row.created_at)}
                {asText(row.original_path) ? ` · was in ${asText(row.original_path)}` : ""}
              </p>
            </div>
            <div className="actions">
              {row.scan_id ? <a className="button secondary" href={`#/report/${encodeURIComponent(row.scan_id)}`}>Why</a> : null}
              <button type="button" disabled={Boolean(busy)} onClick={() => restore(row.id)}>
                Restore
              </button>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
