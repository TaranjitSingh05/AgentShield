import { useCallback, useEffect, useState } from "react";
import { desktopBridge } from "../domain/desktop.js";
import { PlainText } from "../components/PlainText.jsx";

const STATUS_TONE = {
  not_installed: "failed",
  not_connected: "medium",
  connected: "ok",
  needs_restart: "flag",
};

function ErrorBanner({ error }) {
  if (!error) return null;
  if (typeof error === "string") {
    return (
      <p className="banner" role="alert">
        {error}
      </p>
    );
  }
  return (
    <div className="banner" role="alert">
      <p>{error.message}</p>
      {error.fix ? <p className="muted">{error.fix}</p> : null}
      {error.detail ? <p className="muted">{error.detail}</p> : null}
    </div>
  );
}

function shortenPath(fullPath, max = 48) {
  if (!fullPath || fullPath.length <= max) return fullPath;
  const tail = fullPath.slice(-(max - 1));
  return `…${tail}`;
}

function ConfigPathRow({ path }) {
  const [note, setNote] = useState("");
  if (!path) return null;

  async function onCopy() {
    setNote("");
    try {
      if (!navigator.clipboard?.writeText) throw new Error("unavailable");
      await navigator.clipboard.writeText(path);
      setNote("Copied.");
    } catch {
      setNote("Copy unavailable.");
    }
  }

  return (
    <div className="connect-config-path">
      <span className="muted">Config:</span>{" "}
      <code className="connect-config-path-text" title={path}>
        {shortenPath(path)}
      </code>
      <button type="button" className="secondary connect-copy-btn" onClick={onCopy}>
        Copy
      </button>
      {note ? <span className="muted connect-copy-note">{note}</span> : null}
    </div>
  );
}

function DisconnectDialog({ open, toolName, onCancel, onConfirm, busy }) {
  useEffect(() => {
    if (!open) return undefined;
    function onKey(event) {
      if (event.key === "Escape") onCancel();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);

  if (!open) return null;

  return (
    <div className="connect-dialog-backdrop" role="presentation">
      <div className="connect-dialog" role="alertdialog" aria-modal="true" aria-labelledby="disconnect-title">
        <h3 id="disconnect-title">Disconnect {toolName}?</h3>
        <p>
          AgentShield will be removed from this app&apos;s config. A backup may be created first if the file already
          exists.
        </p>
        <div className="connect-dialog-actions">
          <button type="button" className="secondary" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="button" onClick={onConfirm} disabled={busy}>
            Disconnect
          </button>
        </div>
      </div>
    </div>
  );
}

function connectHelperText(toolId) {
  if (toolId === "claude_code") return "Installs AgentShield hooks in Claude Code settings.";
  return "Adds the AgentShield MCP server to this app's config.";
}

function ToolConnectCard({ tool, bridge, busy, setBusy, onRefresh }) {
  const [preview, setPreview] = useState(null);
  const [connectConfirm, setConnectConfirm] = useState(false);
  const [disconnectOpen, setDisconnectOpen] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [notice, setNotice] = useState("");

  const tone = STATUS_TONE[tool.status] || "medium";
  const isBusy =
    busy === tool.id ||
    busy === `${tool.id}-disconnect` ||
    busy === `${tool.id}-repair` ||
    busy === `${tool.id}-test`;

  async function openConnect() {
    setActionError(null);
    setNotice("");
    setTestResult(null);
    setConnectConfirm(false);
    const result = await bridge.previewAiToolConnect(tool.id);
    if (!result.ok) {
      setActionError(result);
      setPreview(null);
      return;
    }
    setPreview(result);
  }

  async function applyConnect() {
    if (!preview || !connectConfirm) return;
    setBusy(tool.id);
    setActionError(null);
    try {
      const result = await bridge.connectAiTool({ toolId: tool.id, confirmed: true });
      if (!result.ok) {
        setActionError(result);
        return;
      }
      setNotice(
        result.backupPath
          ? `Config saved. Backup: ${result.backupPath}. ${result.restartHint}`
          : `${result.message || "Config saved."} ${result.restartHint || ""}`,
      );
      setPreview(null);
      setConnectConfirm(false);
      await onRefresh();
    } catch {
      setActionError({ message: "AgentShield could not update the config file.", fix: "Close the other app and try again." });
    } finally {
      setBusy("");
    }
  }

  async function runDisconnect() {
    setBusy(`${tool.id}-disconnect`);
    setActionError(null);
    try {
      const result = await bridge.disconnectAiTool({ toolId: tool.id, confirmed: true });
      if (!result.ok) {
        setActionError(result);
        return;
      }
      setNotice(
        result.removed
          ? `AgentShield was removed. ${result.restartHint || ""}`
          : "AgentShield was not in that config.",
      );
      setPreview(null);
      setDisconnectOpen(false);
      await onRefresh();
    } catch {
      setActionError({ message: "Disconnect could not complete.", fix: "Check file permissions and try again." });
    } finally {
      setBusy("");
    }
  }

  async function runRepair() {
    setBusy(`${tool.id}-repair`);
    setActionError(null);
    try {
      const result = await bridge.repairAiTool({ toolId: tool.id, confirmed: true });
      if (!result.ok) {
        setActionError(result);
        return;
      }
      setNotice(`Repair applied. ${result.restartHint || ""}`);
      setPreview(null);
      await onRefresh();
    } catch {
      setActionError({ message: "Repair could not complete.", fix: "Use Connect to preview the file, then try Repair again." });
    } finally {
      setBusy("");
    }
  }

  async function runTest() {
    setBusy(`${tool.id}-test`);
    setActionError(null);
    setTestResult(null);
    try {
      const result = await bridge.testAiToolConnection(tool.id);
      setTestResult(result);
      if (!result.ok) setActionError(result);
    } catch {
      setActionError({
        message: "The connection test could not run.",
        fix: "Finish setup and ensure the Python runtime shipped with AgentShield is intact.",
      });
    } finally {
      setBusy("");
    }
  }

  return (
    <article className={`panel connect-tool-card connect-tool-${tool.status}`}>
      <div className="card-head">
        <h2>{tool.name}</h2>
        <span className="badge" data-tone={tone}>
          {tool.statusLabel}
        </span>
      </div>
      {tool.installedApp ? (
        <ConfigPathRow path={tool.configPath} />
      ) : (
        <p className="muted card-note">Install this app on your PC to connect AgentShield.</p>
      )}
      {tool.parseError ? (
        <p className="banner" role="alert">
          {tool.parseError}
        </p>
      ) : null}
      {tool.hookIssue && tool.repairNeeded ? (
        <p className="banner" role="alert">
          {tool.hookIssue}
        </p>
      ) : null}
      {tool.lastSeenAt ? (
        <p className="muted connect-last-seen">
          Last seen: <time dateTime={tool.lastSeenAt}>{tool.lastSeenAt}</time>
        </p>
      ) : (
        <p className="muted connect-last-seen">Last seen: not yet (connect, restart, then use AgentShield tools).</p>
      )}

      {tool.bypass ? (
        <details className="connect-bypass">
          <summary>Bypass risk</summary>
          <p>{tool.bypass.summary}</p>
          <ol>
            {tool.bypass.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <ul className="doc-links">
            {tool.bypass.docLinks.map((link) => (
              <li key={link.url}>
                <a href={link.url} target="_blank" rel="noreferrer">
                  {link.label}
                </a>
              </li>
            ))}
          </ul>
          {tool.riskyServers?.length ? (
            <p className="banner" role="note">
              Other MCP servers in this config may bypass AgentShield:{" "}
              <strong>{tool.riskyServers.join(", ")}</strong>. Remove or disable them in the host app.
            </p>
          ) : null}
        </details>
      ) : null}

      <div className="connect-tool-actions">
        <button type="button" onClick={openConnect} disabled={!tool.installedApp || isBusy}>
          {preview ? "Refresh preview" : "Connect"}
        </button>
        {tool.configured ? (
          <button
            type="button"
            className="secondary"
            onClick={() => setDisconnectOpen(true)}
            disabled={isBusy}
          >
            Disconnect
          </button>
        ) : null}
        {tool.repairNeeded ? (
          <button type="button" className="secondary" onClick={runRepair} disabled={isBusy}>
            Repair
          </button>
        ) : null}
        <button type="button" className="secondary" onClick={runTest} disabled={isBusy || tool.status === "not_installed"}>
          Test connection
        </button>
      </div>
      <p className="muted connect-action-hint">{connectHelperText(tool.id)}</p>

      {preview ? (
        <>
          <ConnectConfirm
            toolId={tool.id}
            confirm={connectConfirm}
            setConfirm={setConnectConfirm}
            exists={preview.exists}
          />
          <PlainText value={preview.text} />
          <div className="connect-tool-actions">
            <button type="button" onClick={applyConnect} disabled={isBusy || !connectConfirm}>
              Apply this change
            </button>
          </div>
          <p className="muted">{preview.restartHint}</p>
        </>
      ) : null}

      {testResult ? (
        <div className="result-card nested">
          <p role="status">{testResult.message}</p>
          {testResult.tools?.length ? (
            <p className="muted">Tools: {testResult.tools.map((t) => t.name || t).join(", ")}</p>
          ) : null}
        </div>
      ) : null}

      <ErrorBanner error={actionError} />
      {notice ? <p role="status">{notice}</p> : null}

      <DisconnectDialog
        open={disconnectOpen}
        toolName={tool.name}
        busy={busy === `${tool.id}-disconnect`}
        onCancel={() => setDisconnectOpen(false)}
        onConfirm={runDisconnect}
      />
    </article>
  );
}

function ConnectConfirm({ toolId, confirm, setConfirm, exists, label }) {
  const fieldId = `confirm-${toolId}`;
  const defaultLabel = (
    <>
      I reviewed the JSON above. AgentShield may create a <code>.agentshield-backup-…</code> copy before writing.
      {exists ? " This updates my existing file." : " This creates a new file."}
    </>
  );
  return (
    <div className="confirm-row">
      <input
        id={fieldId}
        type="checkbox"
        checked={confirm}
        onChange={(event) => setConfirm(event.target.checked)}
      />
      <label htmlFor={fieldId}>{label || defaultLabel}</label>
    </div>
  );
}

export function Connect() {
  const bridge = desktopBridge();
  const [tools, setTools] = useState([]);
  const [busy, setBusy] = useState("");
  const [loadError, setLoadError] = useState("");

  const refresh = useCallback(async () => {
    if (!bridge?.listAiTools) return;
    try {
      const result = await bridge.listAiTools();
      setTools(result.tools || []);
      setLoadError("");
    } catch {
      setLoadError("Could not load tool status.");
    }
  }, [bridge]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  if (!bridge) {
    return (
      <>
        <h1>Connect AI tools</h1>
        <p className="banner">Open this page from the AgentShield desktop app.</p>
      </>
    );
  }

  return (
    <>
      <h1>Connect AI tools</h1>
      <p className="lede">
        AgentShield adds a guarded MCP server (or Claude Code hooks) to each assistant. Detection is not guaranteed —
        restrict native file, shell, and browser tools in the host as well.
      </p>
      <p className="banner" role="note">
        AgentShield only scans what you route through its tools. Other tools in the assistant can still read files or
        run commands unless you restrict them using that product&apos;s official settings.
      </p>
      {loadError ? (
        <p className="banner" role="alert">
          {loadError}
        </p>
      ) : null}
      <div className="card-grid connect-tools-grid">
        {tools.map((tool) => (
          <ToolConnectCard
            key={tool.id}
            tool={tool}
            bridge={bridge}
            busy={busy}
            setBusy={setBusy}
            onRefresh={refresh}
          />
        ))}
      </div>
      <section className="panel">
        <h2>What AgentShield exposes</h2>
        <ul>
          <li>
            <strong>secure_read_document</strong> — approved files only, scanned first.
          </li>
          <li>
            <strong>scan_content</strong> — web excerpts, tool output, email bodies (with source type).
          </li>
          <li>
            <strong>scan_text</strong> — quick scan of pasted text.
          </li>
          <li>
            <strong>secure_fetch_url</strong> — fetch and scan URLs (off until enabled in Settings).
          </li>
          <li>
            <strong>list_approved_documents</strong> — file names in approved folders only.
          </li>
        </ul>
      </section>
    </>
  );
}