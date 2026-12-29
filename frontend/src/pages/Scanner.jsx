import { useState } from "react";
import { api } from "../domain/api.js";
import { rememberScan } from "../domain/previews.js";
import { describeSession } from "../domain/session.js";
import { asText } from "../domain/view.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { DropZone } from "../components/DropZone.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { Icon } from "../components/Icon.jsx";
import { ResultCard } from "../components/ResultCard.jsx";
import { ScanPulse } from "../components/ScanPulse.jsx";

export function Scanner() {
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [filePreview, setFilePreview] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [resultPreview, setResultPreview] = useState("");

  async function onFile(next) {
    setFile(next);
    setFilePreview("");
    if (!next) return;
    const name = next.name.toLowerCase();
    if (name.endsWith(".txt") || name.endsWith(".text")) {
      try {
        setFilePreview(await next.text());
      } catch {
        setFilePreview("");
      }
    }
  }

  async function submitText(event) {
    event.preventDefault();
    setBusy("text");
    setError(null);
    try {
      const next = await api.scanText(text, describeSession().strategy);
      rememberScan(asText(next.id), text);
      setResult(next);
      setResultPreview(text);
    } catch (err) {
      setError(err);
    } finally {
      setBusy("");
    }
  }

  async function submitFile(event) {
    event.preventDefault();
    if (!file) {
      setError(new Error("Choose a file before checking."));
      return;
    }
    setBusy("file");
    setError(null);
    try {
      const next = await api.scanFile(file, describeSession().strategy);
      rememberScan(asText(next.id), filePreview);
      setResult(next);
      setResultPreview(filePreview);
    } catch (err) {
      setError(err);
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <header className="page-head">
        <p className="kicker">Checkpoint</p>
        <h1>Check a file</h1>
        <p className="lede">Drop a file or paste text. You will see what happened, why, and what to do next.</p>
      </header>
      <ErrorNote error={error} />
      {busy ? <ScanPulse label={busy === "file" ? "Checking this file…" : "Checking this text…"} /> : null}

      <DropZone
        onFile={(next) => {
          onFile(next);
        }}
        disabled={Boolean(busy)}
      >
        <form onSubmit={submitFile}>
          <p className="drop-label">Drop a file here</p>
          <p className="muted">PDF, Word, HTML, Markdown, Office, email, CSV, JSON, RTF, or text.</p>
          <label className="file-button">
            Choose a file
            <input
              type="file"
              accept=".txt,.text,.pdf,.docx,.html,.htm,.md,.markdown,.eml,.xlsx,.csv,.pptx,.rtf,.json"
              onChange={(event) => onFile(event.target.files && event.target.files[0] ? event.target.files[0] : null)}
            />
          </label>
          {file ? (
            <>
              <p>Selected: {file.name}</p>
              <div className="actions center">
                <button type="submit" disabled={Boolean(busy)}>
                  {busy === "file" ? "Checking…" : "Check this file"}
                </button>
              </div>
            </>
          ) : null}
        </form>
      </DropZone>

      <form className="panel" onSubmit={submitText}>
        <div className="card-head">
          <Icon name="paste" />
          <h2>Or paste text</h2>
        </div>
        <label>
          Text to check
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            spellCheck={false}
            placeholder="Paste the text you were about to send to an assistant"
          />
        </label>
        <div className="actions">
          <button type="submit" disabled={Boolean(busy) || !text.trim()}>
            {busy === "text" ? "Checking…" : "Check this text"}
          </button>
        </div>
      </form>

      {result ? (
        <ResultCard report={result} preview={resultPreview} />
      ) : (
        <section className="panel scan-empty">
          <EmptyState
            title="No result yet"
            body="Drop a file or paste text above. The result will show what happened, why, and what to do next."
          />
        </section>
      )}
      <Disclaimer text="Detection is not guaranteed. Prompt injection is adversarial; failed or unclear scans must not be treated as safe." />
    </>
  );
}
