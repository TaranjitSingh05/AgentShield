import { useEffect, useState } from "react";
import { desktopBridge } from "../domain/desktop.js";
import { openRoute } from "../domain/route.js";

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

export function Setup() {
  const bridge = desktopBridge();
  const [step, setStep] = useState(0);
  const [folders, setFolders] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!bridge) return;
    bridge.getSetupState().then((state) => {
      if (state.setupComplete) openRoute("#/");
      else if (state.approvedDirs?.length) setFolders(state.approvedDirs);
    });
  }, [bridge]);

  if (!bridge) {
    return (
      <>
        <h1>Setup</h1>
        <p className="banner">Open this page from the AgentShield desktop app to run first-time setup.</p>
      </>
    );
  }

  async function addFolder() {
    setError("");
    const picked = await bridge.pickApprovedFolder();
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
      openRoute("#/connect");
    } catch {
      setError("Setup could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  const intro = STEPS[step];

  return (
    <>
      <h1>Welcome to AgentShield</h1>
      <p className="lede">A short setup so you never need to edit config files by hand.</p>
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
              {busy ? "Saving…" : "Finish setup"}
            </button>
          )}
        </div>
      </section>
    </>
  );
}