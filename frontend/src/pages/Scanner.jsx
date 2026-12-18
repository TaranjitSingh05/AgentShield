import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { rememberScan } from "../domain/previews.js";
import { openRoute } from "../domain/route.js";
import { describeSession } from "../domain/session.js";
import { asText, strategyOptions } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { PlainText } from "../components/PlainText.jsx";

export function Scanner() {
  const version = useSessionVersion();
  const metaState = useAsync(() => api.meta(), [version]);
  const options = strategyOptions(metaState.data);
  const [strategy, setStrategy] = useState(() => describeSession().strategy);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [filePreview, setFilePreview] = useState("");
  const [fileNote, setFileNote] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState(null);

  useEffect(() => {
    setStrategy(describeSession().strategy);
  }, [version]);

  async function onFile(event) {
    const next = event.target.files && event.target.files[0] ? event.target.files[0] : null;
    setFile(next);
    setFilePreview("");
    setFileNote("");
    if (!next) return;
    const name = next.name.toLowerCase();
    if (name.endsWith(".txt") || name.endsWith(".text")) {
      try {
        setFilePreview(await next.text());
        setFileNote("Plain-text preview of the selected file.");
      } catch {
        setFileNote("The file could not be read for preview. The scan can still be sent to the API.");
      }
      return;
    }
    setFileNote("Preview stays on the file name for this type. Detector findings come back from the API after the scan.");
  }

  async function submitText(event) {
    event.preventDefault();
    setBusy("text");
    setError(null);
    try {
      const result = await api.scanText(text, strategy);
      rememberScan(asText(result.id), text);
      openRoute(`#/report/${encodeURIComponent(result.id)}`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy("");
    }
  }

  async function submitFile(event) {
    event.preventDefault();
    if (!file) {
      setError(new Error("Choose a file before scanning."));
      return;
    }
    setBusy("file");
    setError(null);
    try {
      const result = await api.scanFile(file, strategy);
      rememberScan(asText(result.id), filePreview);
      openRoute(`#/report/${encodeURIComponent(result.id)}`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy("");
    }
  }

  const preview = file ? filePreview : text;

  return (
    <>
      <h1>Document scanner</h1>
      <p className="lede">Send text or a file to the API. Findings are produced by the security engine on the server.</p>
      <Disclaimer text={metaState.data?.disclaimer} />
      <ErrorNote error={metaState.error} />
      <ErrorNote error={error} />
      <form className="panel form-grid" onSubmit={submitText}>
        <label>
          Strategy
          <select value={strategy} onChange={(event) => setStrategy(event.target.value)}>
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="span-2">
          Document text
          <textarea value={text} onChange={(event) => setText(event.target.value)} spellCheck={false} />
        </label>
        <div className="actions">
          <button type="submit" disabled={Boolean(busy) || !text.trim()}>
            {busy === "text" ? "Scanning…" : "Scan text"}
          </button>
        </div>
      </form>
      <form className="panel form-grid" onSubmit={submitFile}>
        <label className="span-2">
          Document file
          <input type="file" accept=".txt,.text,.pdf,.docx" onChange={onFile} />
        </label>
        {fileNote ? <p className="muted span-2">{fileNote}</p> : null}
        <div className="actions">
          <button type="submit" disabled={Boolean(busy) || !file}>
            {busy === "file" ? "Scanning…" : "Scan file"}
          </button>
        </div>
      </form>
      <section className="panel">
        <h2>Plain-text preview</h2>
        <p className="muted">The preview shows the characters you entered. Markup is not interpreted.</p>
        {preview ? <PlainText value={preview} /> : <p className="muted">Nothing to preview yet.</p>}
      </section>
    </>
  );
}
