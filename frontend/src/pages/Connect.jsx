import { useState } from "react";
import { desktopBridge } from "../domain/desktop.js";
import { PlainText } from "../components/PlainText.jsx";

const WARNING =
  "AgentShield protects only what your assistant routes through its MCP tools. Turn off or restrict other file-reading, browser, and shell tools—or the model can skip the document checkpoint. The action guard (check_action) works the same way: a cooperating agent is protected; a hostile or unconfigured agent can bypass it.";

export function Connect() {
  const bridge = desktopBridge();
  const [preview, setPreview] = useState(null);
  const [copyStatus, setCopyStatus] = useState("");
  const [confirmPath, setConfirmPath] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [testResult, setTestResult] = useState(null);
  const [busy, setBusy] = useState("");

  if (!bridge) {
    return (
      <>
        <h1>Connect AI tools</h1>
        <p className="banner">Open this page from the AgentShield desktop app.</p>
      </>
    );
  }

  const wrote = Boolean(message);
  const tested = Boolean(testResult && testResult.ok);
  const step = preview ? (wrote ? (tested ? 4 : 3) : 2) : 1;

  async function loadPreview(target) {
    setError("");
    setMessage("");
    setConfirmPath("");
    setTestResult(null);
    const result = await bridge.previewToolConfig(target);
    setPreview({ ...result, target });
  }

  async function copyConfig() {
    if (!preview?.text) return;
    try {
      await navigator.clipboard.writeText(preview.text);
      setCopyStatus("Copied.");
    } catch {
      setCopyStatus("Could not copy. Select the text and copy it yourself.");
    }
  }

  async function applyConfig() {
    if (!preview) return;
    setBusy("apply");
    setError("");
    setMessage("");
    try {
      const result = await bridge.applyToolConfig({
        target: preview.target,
        confirmed: true,
      });
      if (!result.ok) {
        setError(result.error || "The config file was not updated.");
        return;
      }
      setMessage(
        result.backupPath
          ? `Updated ${result.configPath}. A backup was saved at ${result.backupPath}.`
          : `Created ${result.configPath}.`,
      );
      setConfirmPath("");
    } catch {
      setError("The config file was not updated.");
    } finally {
      setBusy("");
    }
  }

  async function runSelfTest() {
    setBusy("test");
    setTestResult(null);
    setError("");
    try {
      const result = await bridge.runSelfTest();
      setTestResult(result);
      if (!result.ok) setError(result.message);
    } catch {
      setError("Self-test could not run.");
    } finally {
      setBusy("");
    }
  }

  async function runMcpProbe() {
    setBusy("mcp");
    setTestResult(null);
    setError("");
    try {
      const result = await bridge.probeMcpGuard();
      setTestResult({
        ok: result.ok,
        message: result.ok
          ? "The connection check passed."
          : result.mcp?.detail || "The connection check did not pass.",
        checks: result.mcp?.checks,
        mcpProbe: true,
      });
      if (!result.ok) setError(result.mcp?.detail || "The connection check did not pass.");
    } catch {
      setError("The connection check could not run.");
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <h1>Connect AI tools</h1>
      <p className="lede">Four short steps. Paths are filled in for you — you do not need an API key.</p>
      <p className="banner" role="note">
        {WARNING}
      </p>
      <section className="panel">
        <h2>What the plug can do</h2>
        <ul>
          <li>
            <strong>secure_read_document</strong> — read approved files only, after scanning.
          </li>
          <li>
            <strong>scan_content</strong> — scan pasted web excerpts, tool output, or email bodies (with source type).
          </li>
          <li>
            <strong>scan_text</strong> — quick scan of pasted text (legacy name).
          </li>
          <li>
            <strong>secure_fetch_url</strong> — fetch and scan a public web page (off until you enable it in Settings).
          </li>
          <li>
            <strong>list_approved_documents</strong> — list file names in approved folders (no contents).
          </li>
        </ul>
        <p className="muted">
          Activity from these tools appears under Activity with the source (file, web, tool output, and so on).
        </p>
      </section>
      <ol className="steps">
        <li className={step >= 1 ? "done" : ""}>
          <span className="step-mark" aria-hidden="true">{step > 1 ? "✓" : "1"}</span>
          <div>
            <h2>Choose an app</h2>
            <div className="actions">
              <button type="button" onClick={() => loadPreview("cursor")}>
                Cursor
              </button>
              <button type="button" className="secondary" onClick={() => loadPreview("claude")}>
                Claude Desktop
              </button>
            </div>
          </div>
        </li>
        <li className={step >= 2 ? "done" : ""}>
          <span className="step-mark" aria-hidden="true">{step > 2 ? "✓" : "2"}</span>
          <div>
            <h2>Review the file</h2>
            {preview ? (
              <>
                <p className="muted">File: {preview.configPath}</p>
                <PlainText value={preview.text} />
                <div className="actions">
                  <button type="button" className="secondary" onClick={copyConfig}>
                    Copy this text
                  </button>
                  {copyStatus ? <span className="muted">{copyStatus}</span> : null}
                </div>
              </>
            ) : (
              <p className="muted">Pick Cursor or Claude Desktop first.</p>
            )}
          </div>
        </li>
        <li className={step >= 3 ? "done" : ""}>
          <span className="step-mark" aria-hidden="true">{step > 3 ? "✓" : "3"}</span>
          <div>
            <h2>Save it</h2>
            {preview ? (
              <>
                {preview.exists ? (
                  <div className="confirm-row">
                    <input
                      id="confirm-config"
                      type="checkbox"
                      checked={confirmPath === preview.configPath}
                      onChange={(event) => setConfirmPath(event.target.checked ? preview.configPath : "")}
                    />
                    <label htmlFor="confirm-config">
                      I understand this will update my existing config (a backup is created first).
                    </label>
                  </div>
                ) : (
                  <p className="muted">A new config file will be created.</p>
                )}
                <button
                  type="button"
                  onClick={applyConfig}
                  disabled={busy === "apply" || (preview.exists && confirmPath !== preview.configPath)}
                >
                  {busy === "apply" ? "Saving…" : preview.exists ? "Update config file" : "Create config file"}
                </button>
              </>
            ) : (
              <p className="muted">Review the file before saving.</p>
            )}
          </div>
        </li>
        <li className={tested ? "done" : ""}>
          <span className="step-mark" aria-hidden="true">{tested ? "✓" : "4"}</span>
          <div>
            <h2>Check it worked</h2>
            <div className="actions">
              <button type="button" className="secondary" onClick={runSelfTest} disabled={Boolean(busy)}>
                {busy === "test" ? "Checking…" : "Check the scan service"}
              </button>
              <button type="button" className="secondary" onClick={runMcpProbe} disabled={Boolean(busy)}>
                {busy === "mcp" ? "Checking…" : "Check the AI-tool plug"}
              </button>
            </div>
            {testResult ? (
              <p role="status">{testResult.message}</p>
            ) : (
              <p className="muted">After you save, run a check. Then restart Cursor or Claude Desktop.</p>
            )}
          </div>
        </li>
      </ol>
      {error ? (
        <p className="banner" role="alert">
          {error}
        </p>
      ) : null}
      {message ? (
        <p role="status">{message}</p>
      ) : null}
    </>
  );
}
