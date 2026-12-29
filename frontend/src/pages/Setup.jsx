import { useEffect, useState } from "react";
import { desktopBridge } from "../domain/desktop.js";
import { openRoute } from "../domain/route.js";
import { resolveSetupView } from "../domain/setup.js";
import { Badge } from "../components/Badge.jsx";

const STEPS = [
  {
    title: "What are approved folders?",
    body:
      "AgentShield only scans files inside folders you approve here. Your AI assistant should read documents through AgentShield tools—not through its own file or shell tools.",
  },
  {
    title: "Pick folders to protect",
    body:
      "Add folders that hold documents your assistant is allowed to read (for example Downloads or a project folder). Files outside these folders are refused automatically.",
  },
];

function serviceTone(status) {
  if (status === "running" || status === "ready") return "ok";
  if (status === "checking") return "failed";
  if (status === "error") return "critical";
  return "failed";
}

export function Setup() {
  const bridge = desktopBridge();
  const [step, setStep] = useState(0);
  const [folders, setFolders] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [setupComplete, setSetupComplete] = useState(false);
  const [wizardActive, setWizardActive] = useState(false);
  const [services, setServices] = useState(null);

  useEffect(() => {
    if (!bridge) return;
    let active = true;
    bridge.getSetupState().then((state) => {
      if (!active) return;
      setSetupComplete(Boolean(state.setupComplete));
      if (state.approvedDirs?.length) setFolders(state.approvedDirs);
      setLoaded(true);
    });
    bridge.getServiceStatus().then((status) => {
      if (active) setServices(status);
    });
    return () => {
      active = false;
    };
  }, [bridge]);

  const view = resolveSetupView({ setupComplete, wizardActive, loaded });

  if (!bridge) {
    return (
      <>
        <h1>Setup</h1>
        <p className="banner">Open this page from the AgentShield desktop app to run first-time setup.</p>
      </>
    );
  }

  if (view === "loading") {
    return (
      <>
        <h1>Setup</h1>
        <p className="muted">Loading…</p>
      </>
    );
  }

  async function addFolder() {
    setError("");
    const picked = await bridge.pickApprovedFolder();
    if (picked.error) {
      setError(picked.error);
      return;
    }
    if (picked.canceled || !picked.path) return;
    if (folders.includes(picked.path)) {
      setError("That folder is already on the list.");
      return;
    }
    setFolders((current) => [...current, picked.path]);
  }

  function removeFolder(path) {
    setFolders((current) => current.filter((entry) => entry !== path));
  }

  async function finish() {
    setBusy(true);
    setError("");
    try {
      const result = await bridge.completeSetup(folders);
      if (!result.ok) {
        setError(result.error || "Setup could not be saved.");
        return;
      }
      setSetupComplete(true);
      setWizardActive(false);
      if (!setupComplete) {
        openRoute("#/connect");
        return;
      }
      const status = await bridge.getServiceStatus();
      setServices(status);
    } catch {
      setError("Setup could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  function startWizardAgain() {
    setError("");
    setStep(0);
    setWizardActive(true);
  }

  async function resetFirstRun() {
    const ok = window.confirm(
      "Reset to first-run state?\n\nApproved folders will be cleared and you will walk through setup again. Your stored API key is kept and is not shown here.",
    );
    if (!ok) return;
    setBusy(true);
    setError("");
    try {
      const result = await bridge.resetSetup({ keepApprovedDirs: false });
      if (!result?.ok) {
        setError("Setup could not be reset.");
        return;
      }
      setSetupComplete(false);
      setWizardActive(true);
      setFolders([]);
      setStep(0);
    } catch {
      setError("Setup could not be reset.");
    } finally {
      setBusy(false);
    }
  }

  if (view === "complete") {
    return (
      <>
        <h1>Setup</h1>
        <p className="lede">Initial setup is complete. Review your approved folders and local services below.</p>
        <section className="panel">
          <h2>Approved folders</h2>
          {folders.length ? (
            <ul>
              {folders.map((folder) => (
                <li key={folder}>
                  <code>{folder}</code>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No approved folders are saved.</p>
          )}
        </section>
        {services ? (
          <section className="panel services" aria-label="Local services">
            <h2>Desktop services</h2>
            <ul className="service-list">
              <li>
                <span>Scan API (backend)</span>
                <Badge tone={serviceTone(services.backend?.status)}>{services.backend?.status || "unknown"}</Badge>
                {services.backend?.detail ? <span className="muted">{services.backend.detail}</span> : null}
              </li>
              <li>
                <span>MCP guard</span>
                <Badge tone={serviceTone(services.mcp?.status)}>{services.mcp?.status || "unknown"}</Badge>
                {services.mcp?.detail ? <span className="muted">{services.mcp.detail}</span> : null}
              </li>
            </ul>
          </section>
        ) : null}
        <section className="panel">
          <h2>Run setup again</h2>
          <p className="muted">
            Change approved folders or walk through the wizard again. Your API key stays in your user data folder and is
            never shown on this page.
          </p>
          <div className="actions">
            <button type="button" onClick={startWizardAgain} disabled={busy}>
              Run setup again
            </button>
            <button type="button" className="secondary" onClick={resetFirstRun} disabled={busy}>
              {busy ? "Resetting…" : "Reset to first-run state"}
            </button>
          </div>
        </section>
        {error ? (
          <p className="banner" role="alert">
            {error}
          </p>
        ) : null}
      </>
    );
  }

  const intro = STEPS[step];

  return (
    <>
      <h1>{setupComplete ? "Setup again" : "Welcome to AgentShield"}</h1>
      <p className="lede">A short setup so you never need to edit config files by hand.</p>
      <ol className="steps compact">
        {STEPS.map((item, index) => (
          <li key={item.title} className={index < step ? "done" : index === step ? "current" : ""}>
            <span className="step-mark" aria-hidden="true">{index < step ? "✓" : String(index + 1)}</span>
            <span>{item.title}</span>
          </li>
        ))}
      </ol>
      <section className="panel">
        <h2>{intro.title}</h2>
        <p>{intro.body}</p>
        {step === 1 ? (
          <>
            <ul>
              {folders.length === 0 ? <li className="muted">No folders yet. Add at least one.</li> : null}
              {folders.map((folder) => (
                <li key={folder}>
                  <code>{folder}</code>{" "}
                  <button type="button" className="secondary" onClick={() => removeFolder(folder)}>
                    Remove
                  </button>
                </li>
              ))}
            </ul>
            <div className="actions">
              <button type="button" onClick={addFolder}>
                Add folder…
              </button>
            </div>
          </>
        ) : null}
        {error ? (
          <p className="banner" role="alert">
            {error}
          </p>
        ) : null}
        <div className="actions">
          {setupComplete && step === 0 ? (
            <button type="button" className="secondary" onClick={() => setWizardActive(false)} disabled={busy}>
              Back to settings
            </button>
          ) : null}
          {step > 0 ? (
            <button type="button" className="secondary" onClick={() => setStep((value) => value - 1)}>
              Back
            </button>
          ) : null}
          {step < STEPS.length - 1 ? (
            <button type="button" onClick={() => setStep((value) => value + 1)}>
              Continue
            </button>
          ) : (
            <button type="button" onClick={finish} disabled={busy || folders.length === 0}>
              {busy ? "Saving…" : setupComplete ? "Save changes" : "Finish setup"}
            </button>
          )}
        </div>
      </section>
    </>
  );
}