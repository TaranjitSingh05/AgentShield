import { useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge } from "../domain/desktop.js";
import { asText, formatScore, formatWhen } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";

export function WatchedFolders() {
  const version = useSessionVersion();
  const bridge = desktopBridge();
  const [reload, setReload] = useState(0);
  const [busy, setBusy] = useState("");
  const [formError, setFormError] = useState("");
  const [manualPath, setManualPath] = useState("");
  const status = useAsync(() => api.watcherStatus(), [version, reload]);
  const folders = useAsync(() => api.listWatchedFolders(), [version, reload]);
  const flagged = useAsync(() => api.listFlagged(), [version, reload]);
  const list = Array.isArray(folders.data?.folders) ? folders.data.folders : [];
  const flaggedRows = Array.isArray(flagged.data?.results) ? flagged.data.results : [];

  function refresh() {
    setReload((value) => value + 1);
  }

  async function addPath(folderPath) {
    setFormError("");
    setBusy("add");
    try {
      await api.addWatchedFolder(folderPath);
      setManualPath("");
      refresh();
    } catch (error) {
      setFormError(error.message || "The folder could not be added.");
    } finally {
      setBusy("");
    }
  }

  async function pickFolder() {
    if (!bridge?.pickWatchedFolder) {
      setFormError("Choose a folder in the desktop app, or paste a folder path below.");
      return;
    }
    const picked = await bridge.pickWatchedFolder();
    if (picked?.canceled || !picked.path) return;
    await addPath(picked.path);
  }

  async function removeFolder(id) {
    setFormError("");
    setBusy(id);
    try {
      await api.removeWatchedFolder(id);
      refresh();
    } catch (error) {
      setFormError(error.message || "The folder could not be removed.");
    } finally {
      setBusy("");
    }
  }

  async function toggleFolder(id, enabled) {
    setFormError("");
    setBusy(id);
    try {
      await api.setWatchedFolderEnabled(id, enabled);
      refresh();
    } catch (error) {
      setFormError(error.message || "The folder could not be updated.");
    } finally {
      setBusy("");
    }
  }

  function onManualSubmit(event) {
    event.preventDefault();
    const next = manualPath.trim();
    if (!next) {
      setFormError("Enter a folder path.");
      return;
    }
    addPath(next);
  }

  return (
    <>
      <h1>Watched folders</h1>
      <p className="lede">
        AgentShield watches folders you choose and scans new or changed supported files with the same engine as the
        document scanner. Allowed files stay in place. Flagged files are listed here for review. Blocked files and
        files that fail to scan are moved to quarantine, never deleted. Detection is not guaranteed.
      </p>
      <Disclaimer text={status.data?.disclaimer} />
      <ErrorNote error={status.error || folders.error || flagged.error} />
      {formError ? <p className="banner">{formError}</p> : null}
      <section className="panel">
        <h2>Watcher status</h2>
        <dl className="facts">
          <div>
            <dt>Loop</dt>
            <dd>{status.data?.running ? "Running" : "Stopped"}</dd>
          </div>
          <div>
            <dt>Folders</dt>
            <dd>{status.data?.folder_count ?? "—"}</dd>
          </div>
          <div>
            <dt>Flagged</dt>
            <dd>{status.data?.flagged_count ?? "—"}</dd>
          </div>
          <div>
            <dt>Quarantined</dt>
            <dd>{status.data?.quarantine_count ?? "—"}</dd>
          </div>
        </dl>
        <p className="muted">
          Unchanged files are not re-scanned. Files still being written are skipped until their size and time settle.
          Large folders are walked in bounded batches so the watcher does not load the whole tree at once.
        </p>
      </section>
      <section className="panel">
        <h2>Folders</h2>
        <div className="actions">
          <button type="button" onClick={pickFolder} disabled={Boolean(busy)}>
            {bridge ? "Add folder…" : "Add folder (desktop app)"}
          </button>
        </div>
        <form className="form-grid" onSubmit={onManualSubmit} style={{ marginTop: 12 }}>
          <label className="span-2">
            Folder path
            <input
              value={manualPath}
              onChange={(event) => setManualPath(event.target.value)}
              placeholder="Paste a folder path"
              maxLength={1000}
            />
          </label>
          <div className="actions">
            <button type="submit" disabled={Boolean(busy)}>
              Watch this path
            </button>
          </div>
        </form>
        {folders.loading ? <p role="status">Loading watched folders…</p> : null}
        {list.length === 0 && !folders.loading ? <p className="muted">No folders are watched yet.</p> : null}
        {list.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Path</th>
                  <th>Enabled</th>
                  <th>Added</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {list.map((row) => (
                  <tr key={row.id}>
                    <td>{asText(row.path)}</td>
                    <td>{row.enabled ? "Yes" : "Paused"}</td>
                    <td>{formatWhen(row.created_at)}</td>
                    <td>
                      <div className="actions">
                        <button
                          type="button"
                          className="secondary"
                          disabled={Boolean(busy)}
                          onClick={() => toggleFolder(row.id, !row.enabled)}
                        >
                          {row.enabled ? "Pause" : "Resume"}
                        </button>
                        <button type="button" className="secondary" disabled={Boolean(busy)} onClick={() => removeFolder(row.id)}>
                          Remove
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
      <section className="panel">
        <h2>Flagged for review</h2>
        <p className="muted">These files stayed in their folders. Open the scan report to see why they were flagged.</p>
        {flagged.loading ? <p role="status">Loading flagged files…</p> : null}
        {flaggedRows.length === 0 && !flagged.loading ? <p className="muted">No flagged files waiting for review.</p> : null}
        {flaggedRows.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>When</th>
                  <th>Name</th>
                  <th>Path</th>
                  <th>Risk</th>
                  <th>Report</th>
                </tr>
              </thead>
              <tbody>
                {flaggedRows.map((row) => (
                  <tr key={row.id}>
                    <td>{formatWhen(row.created_at)}</td>
                    <td>{asText(row.filename)}</td>
                    <td>{asText(row.path)}</td>
                    <td>{formatScore(row.risk_score)}</td>
                    <td>
                      {row.scan_id ? <a href={`#/report/${encodeURIComponent(row.scan_id)}`}>View report</a> : "—"}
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
