import { useState } from "react";
import { api } from "../domain/api.js";
import { asText, formatWhen } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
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
      setNote(`Restored ${asText(result.filename) || "file"} to ${asText(result.restored_path) || "its original folder"}. It will be scanned again on the next watch cycle.`);
      setReload((value) => value + 1);
    } catch (error) {
      setFormError(error.message || "The file could not be restored.");
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <h1>Quarantine</h1>
      <p className="lede">
        Blocked files and files that failed to scan are moved here. AgentShield never deletes them. Restore puts a file
        back in its original folder when that folder still exists. Detection is not guaranteed.
      </p>
      <Disclaimer text={status.data?.disclaimer} />
      <ErrorNote error={status.error || listed.error} />
      {formError ? <p className="banner">{formError}</p> : null}
      {note ? <p>{note}</p> : null}
      <section className="panel">
        <h2>Held files</h2>
        <p className="muted">{status.data?.quarantine_count ?? 0} file(s) currently in quarantine.</p>
        {listed.loading ? <p role="status">Loading quarantine…</p> : null}
        {rows.length === 0 && !listed.loading ? <p className="muted">Quarantine is empty.</p> : null}
        {rows.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>When</th>
                  <th>Name</th>
                  <th>Original path</th>
                  <th>Reason</th>
                  <th>Report</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td>{formatWhen(row.created_at)}</td>
                    <td>{asText(row.filename)}</td>
                    <td>{asText(row.original_path)}</td>
                    <td>{asText(row.reason)}</td>
                    <td>
                      {row.scan_id ? <a href={`#/report/${encodeURIComponent(row.scan_id)}`}>View report</a> : "—"}
                    </td>
                    <td>
                      <button type="button" disabled={Boolean(busy)} onClick={() => restore(row.id)}>
                        Restore
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </>
  );
}
