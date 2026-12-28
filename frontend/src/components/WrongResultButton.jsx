import { useState } from "react";
import { saveWrongResultReport } from "../domain/wrongResultFeedback.js";
import { asText } from "../domain/view.js";

export function WrongResultButton({ report }) {
  const [open, setOpen] = useState(false);
  const [comment, setComment] = useState("");
  const [note, setNote] = useState("");

  if (!report) return null;

  function submit() {
    saveWrongResultReport({
      scan_id: asText(report.id),
      decision: report.decision,
      status: report.status,
      filename: asText(report.filename),
      comment,
    });
    setNote("Thanks — saved on this device only.");
    setOpen(false);
    setComment("");
  }

  return (
    <div className="wrong-result">
      <button type="button" className="button secondary" onClick={() => setOpen((v) => !v)}>
        Report a wrong result
      </button>
      {open ? (
        <section className="panel nested">
          <p className="muted">
            Optional note for your own records. Nothing is sent to a server; export reports from Advanced.
          </p>
          <label className="stack">
            <span>What looks wrong? (optional)</span>
            <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} />
          </label>
          <div className="actions">
            <button type="button" className="button" onClick={submit}>
              Save locally
            </button>
            <button type="button" className="button secondary" onClick={() => setOpen(false)}>
              Cancel
            </button>
          </div>
        </section>
      ) : null}
      {note ? <p className="muted">{note}</p> : null}
    </div>
  );
}