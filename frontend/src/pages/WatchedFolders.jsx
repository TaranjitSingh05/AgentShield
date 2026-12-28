import { useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge } from "../domain/desktop.js";
import { asText, formatWhen } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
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
      <header className="page-head">
        <p className="kicker">Automatic checks</p>
        <h1>Watched folders</h1>
        <p className="lede">
          Pick folders on this PC. New or changed files are checked automatically. Allowed files stay put. Files that
          need a look stay in the folder. Blocked files are moved to Quarantine — never deleted.
        </p>
      </header>
      <Disclaimer text={status.data?.disclaimer} />
      <ErrorNote error={status.error || folders.error || flagged.error} />
      {formError ? <p className="banner">{formError}</p> : null}

      <section className="panel">
        <h2>Folders</h2>
        <p className="muted">
          Watching is {status.data?.running ? "on" : "off"}
          {status.data ? ` · ${status.data.folder_count} folder(s)` : ""}.
        </p>
        <div className="actions">
          <button type="button" onClick={pickFolder} disabled={Boolean(busy)}>
            {bridge ? "Add folder…" : "Add folder (desktop app)"}
          </button>
        </div>
        <form className="form-grid" onSubmit={onManualSubmit}>
          <label className="span-2">
            Or paste a folder path
            <input
              value={manualPath}
              onChange={(event) => setManualPath(event.target.value)}
              placeholder="C:\\Users\\You\\Documents"
              maxLength={1000}
            />
          </label>
          <div className="actions">
            <button type="submit" disabled={Boolean(busy)}>
              Watch this path
            </button>
          </div>
        </form>
        {folders.loading ? <p role="status">Loading folders…</p> : null}
        {list.length === 0 && !folders.loading ? (
          <EmptyState
            kind="folder"
            title="No folders yet"
            body="Add a folder that holds documents your assistant might read."
          />
        ) : null}
        <ul className="simple-list">
          {list.map((row) => (
            <li key={row.id} className="simple-item">
              <div>
                <p className="item-title mono">{asText(row.path)}</p>
                <p className="muted">
                  {row.enabled ? "Watching" : "Paused"} · added {formatWhen(row.created_at)}
                </p>
              </div>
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
            </li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <h2>Needs a look</h2>
        <p className="muted">These files stayed in their folders. Open Why to see the highlighted reason.</p>
        {flagged.loading ? <p role="status">Loading files that need a look…</p> : null}
        {flaggedRows.length === 0 && !flagged.loading ? (
          <EmptyState
            title="Nothing waiting"
            body="When a watched file is flagged, it will be listed here."
            action={<a className="button secondary" href="#/scan">Check a file</a>}
          />
        ) : null}
        <ul className="simple-list">
          {flaggedRows.map((row) => (
            <li key={row.id} className="simple-item">
              <div>
                <p className="item-title">{asText(row.filename)}</p>
                <p className="muted">
                  {formatWhen(row.created_at)} · {asText(row.path)}
                </p>
              </div>
              <div className="actions">
                {row.scan_id ? (
                  <a className="button" href={`#/report/${encodeURIComponent(row.scan_id)}`}>
                    Why
                  </a>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
