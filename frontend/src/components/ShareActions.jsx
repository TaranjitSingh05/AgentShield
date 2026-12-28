import { useState } from "react";
import {
  copySummaryText,
  copyText,
  downloadText,
  htmlReport,
  reportFilename,
} from "../domain/reportShare.js";

export function ShareActions({ detail, preview }) {
  const [note, setNote] = useState("");

  async function onCopy() {
    setNote("");
    try {
      await copyText(copySummaryText(detail, preview));
      setNote("Summary copied. You can paste it into an email or chat.");
    } catch {
      setNote("Copy did not work. Use Save report instead.");
    }
  }

  function onSave() {
    setNote("");
    downloadText(reportFilename(detail, "html"), htmlReport(detail, preview), "text/html;charset=utf-8");
    setNote("Report saved as an HTML file.");
  }

  return (
    <div className="share-actions">
      <button type="button" className="secondary" onClick={onCopy}>
        Copy summary
      </button>
      <button type="button" className="secondary" onClick={onSave}>
        Save report
      </button>
      {note ? <p className="muted share-note" role="status">{note}</p> : null}
    </div>
  );
}
