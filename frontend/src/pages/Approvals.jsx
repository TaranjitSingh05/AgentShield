import { useEffect, useState } from "react";
import { desktopBridge } from "../domain/desktop.js";
import { formatWhen } from "../domain/view.js";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { EmptyState } from "../components/EmptyState.jsx";

const ACTION_LABELS = {
  send_email: "Send email",
  upload_or_post_data: "Upload or post data",
  run_command: "Run command",
  delete_or_modify_files: "Delete or change files",
  install_software: "Install software",
  make_payment: "Make a payment",
  share_credentials: "Share credentials",
  other: "Other sensitive step",
};

export function Approvals() {
  const bridge = desktopBridge();
  const [pending, setPending] = useState([]);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState("");

  useEffect(() => {
    if (!bridge) return undefined;
    let active = true;
    const refresh = () => {
      bridge.listPendingApprovals().then((result) => {
        if (!active) return;
        if (!result?.ok) {
          setError("Could not load pending approvals.");
          return;
        }
        setPending(Array.isArray(result.pending) ? result.pending : []);
        setError("");
      });
    };
    refresh();
    const timer = window.setInterval(refresh, 3000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [bridge]);

  if (!bridge) {
    return (
      <>
        <h1>Approvals</h1>
        <p className="banner">Open this page from the AgentShield desktop app.</p>
      </>
    );
  }

  async function resolve(id, mode) {
    setBusyId(id);
    setError("");
    try {
      const result = await bridge.resolveApproval({ id, mode });
      if (!result?.ok) {
        setError(result?.error || "That approval could not be updated.");
        return;
      }
      setPending((rows) => rows.filter((row) => String(row.id) !== String(id)));
    } catch {
      setError("That approval could not be updated.");
    } finally {
      setBusyId("");
    }
  }

  return (
    <>
      <header className="page-head">
        <p className="kicker">Action guard</p>
        <h1>Approvals</h1>
        <p className="lede wide">
          When an AI assistant asks to do something risky after seeing suspicious or untrusted content,
          AgentShield pauses here. This only works if the assistant calls <code>check_action</code> — a
          hostile or unconfigured agent can skip it.
        </p>
      </header>
      <ErrorNote error={error} />
      {pending.length === 0 ? (
        <EmptyState
          title="Nothing waiting"
          body="When the MCP guard blocks a sensitive step, you will get a desktop notification and the request will show up here."
        />
      ) : (
        <ol className="timeline expand-timeline">
          {pending.map((item) => {
            const label = ACTION_LABELS[item.action_type] || item.action_type;
            const taint = Array.isArray(item.taint_summaries) ? item.taint_summaries : [];
            return (
              <li key={item.id} className="panel">
                <p className="muted">{formatWhen(item.created_at)}</p>
                <h2>{label}</h2>
                <p>
                  <strong>Target:</strong> {item.target}
                </p>
                <p>
                  <strong>What the agent wants:</strong> {item.summary}
                </p>
                <p>
                  <strong>Why it stopped:</strong> {item.guard_reason}
                </p>
                {taint.length ? (
                  <div>
                    <strong>Session taint (content seen earlier):</strong>
                    <ul>
                      {taint.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                <p className="muted">Expires {formatWhen(item.expires_at)} — no response counts as deny.</p>
                <div className="actions">
                  <button
                    type="button"
                    disabled={busyId === item.id}
                    onClick={() => resolve(item.id, "approve_once")}
                  >
                    Approve once
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={busyId === item.id}
                    onClick={() => resolve(item.id, "deny")}
                  >
                    Deny
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={busyId === item.id}
                    onClick={() => resolve(item.id, "always_deny")}
                  >
                    Deny and always deny
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}