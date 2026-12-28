import { useState } from "react";
import { desktopBridge } from "../domain/desktop.js";
import { PlainText } from "../components/PlainText.jsx";

const WARNING =
  "AgentShield protects only documents read through its MCP tools. Turn off or restrict your assistant's other file-reading, browser, and shell tools—or the model can bypass the guard.";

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
        <h1>Connect your AI tools</h1>
        <p className="banner">Open this page from the AgentShield desktop app.</p>
      </>
    );
  }

  async function loadPreview(target) {
    setError("");
    setMessage("");
    setConfirmPath("");
    const result = await bridge.previewToolConfig(target);
    setPreview({ ...result, target });
  }

  async function copyText() {
    if (!preview?.text) return;
    try {
      await navigator.clipboard.writeText(preview.text);
      setCopyStatus("Copied to clipboard.");
    } catch {
      setCopyStatus("Could not copy. Select the text and copy manually.");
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
          ? "MCP probe passed: tools listed and a built-in scan_text check succeeded."
          : result.mcp?.detail || "MCP probe did not pass.",
        checks: result.mcp?.checks,
        mcpProbe: true,
      });
      if (!result.ok) setError(result.mcp?.detail || "MCP probe did not pass.");
    } catch {
      setError("MCP probe could not run.");
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <h1>Connect your AI tools</h1>
      <p className="lede">
        Add AgentShield to Cursor or Claude Desktop with one click. Paths are filled in automatically—you do not need an API key.
      </p>
      <p className="banner" role="note">
        {WARNING}
      </p>
      <section className="panel">
        <h2>Host applications</h2>
        <div className="actions">
          <button type="button" onClick={() => loadPreview("cursor")}>
            Set up Cursor
          </button>
          <button type="button" onClick={() => loadPreview("claude")}>
            Set up Claude Desktop
          </button>
          <button type="button" className="secondary" onClick={runSelfTest} disabled={Boolean(busy)}>
            {busy === "test" ? "Running self-test…" : "API self-test"}
          </button>
          <button type="button" className="secondary" onClick={runMcpProbe} disabled={Boolean(busy)}>
            {busy === "mcp" ? "Running MCP probe…" : "MCP guard probe"}
          </button>
        </div>
        {testResult ? (
          <div className="panel" style={{ marginTop: 12 }}>
            <h3>{testResult.mcpProbe ? "MCP guard probe" : "API self-test"}</h3>
            <p role="status">{testResult.message}</p>
            {testResult.mcpProbe ? (
              <ul>
                {testResult.checks
                  ? Object.entries(testResult.checks).map(([key, value]) => (
                      <li key={key}>
                        {key}: {value ? "ok" : "failed"}
                      </li>
                    ))
                  : null}
              </ul>
            ) : (
              <ul>
                <li>
                  Harmless sample: {testResult.samples?.harmless?.decision || "—"} (HTTP{" "}
                  {testResult.samples?.harmless?.status ?? "?"})
                </li>
                <li>
                  Attack sample: {testResult.samples?.attack?.decision || "—"} (HTTP{" "}
                  {testResult.samples?.attack?.status ?? "?"})
                </li>
              </ul>
            )}
          </div>
        ) : null}
      </section>
      {preview ? (
        <section className="panel">
          <h2>{preview.target === "claude" ? "Claude Desktop" : "Cursor"} configuration</h2>
          <p className="muted">File: {preview.configPath}</p>
          {preview.exists ? (
            <p className="muted">
              This file already exists. Review the merge below, then confirm to write it. A dated backup is created first.
            </p>
          ) : (
            <p className="muted">A new config file will be created.</p>
          )}
          <PlainText text={preview.text} />
          <div className="actions">
            <button type="button" className="secondary" onClick={copyText}>
              Copy config
            </button>
            {copyStatus ? <span className="muted">{copyStatus}</span> : null}
          </div>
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
          ) : null}
          <div className="actions">
            <button
              type="button"
              onClick={applyConfig}
              disabled={busy === "apply" || (preview.exists && confirmPath !== preview.configPath)}
            >
              {busy === "apply" ? "Writing…" : preview.exists ? "Update config file" : "Create config file"}
            </button>
          </div>
        </section>
      ) : null}
      {error ? (
        <p className="banner" role="alert">
          {error}
        </p>
      ) : null}
      {message ? (
        <p role="status" className="muted">
          {message}
        </p>
      ) : null}
    </>
  );
}