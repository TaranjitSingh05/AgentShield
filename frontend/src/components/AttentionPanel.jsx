import { asText } from "../domain/view.js";

export function AttentionPanel({ open, status, busy, error, onClose, onReview, onReviewAll }) {
  if (!open || !status) return null;
  const items = Array.isArray(status.items) ? status.items : [];
  const reviewable = items.filter((item) => item.reviewable);
  return (
    <div className="help-overlay">
      <button type="button" className="help-backdrop" aria-label="Close attention list" onClick={onClose} />
      <aside className="help-panel" role="dialog" aria-labelledby="attention-title" aria-modal="true">
        <div className="help-bar">
          <h2 id="attention-title">{status.title}</h2>
          <button type="button" className="secondary" onClick={onClose}>
            Close
          </button>
        </div>
        <p>{status.caption}</p>
        {status.reason && status.key !== "protected" ? <p className="muted">{status.reason}</p> : null}
        {error ? <p className="banner">{asText(error.message) || "The list could not be updated."}</p> : null}
        {status.key === "protected" && items.length === 0 ? (
          <p>Nothing needs a look. The checkpoint is on. Detection is not guaranteed.</p>
        ) : null}
        {reviewable.length > 0 ? (
          <p>
            <button type="button" disabled={Boolean(busy)} onClick={onReviewAll}>
              Mark all as reviewed
            </button>
          </p>
        ) : null}
        <ul className="attention-list">
          {items.map((item) => (
            <li key={item.key || `${item.kind}:${item.id}`} className="simple-item">
              <div>
                <p className="item-title">{titleFor(item)}</p>
                <p className="muted">{asText(item.reason)}</p>
              </div>
              <div className="actions attention-actions">
                {item.href ? (
                  <a className="button secondary" href={item.href} onClick={onClose}>
                    {asText(item.action_label) || "Open"}
                  </a>
                ) : null}
                {item.reviewable ? (
                  <button
                    type="button"
                    disabled={Boolean(busy)}
                    onClick={() => onReview(item.review_kind, item.id, "reviewed")}
                  >
                    Mark as reviewed
                  </button>
                ) : null}
                {item.dismissible ? (
                  <button
                    type="button"
                    className="secondary"
                    disabled={Boolean(busy)}
                    onClick={() => onReview(item.review_kind, item.id, "dismissed")}
                  >
                    Dismiss
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
        {reviewable.length === 1 ? (
          <p className="muted">Mark as reviewed records that a person looked. It does not allow a blocked file.</p>
        ) : null}
      </aside>
    </div>
  );
}

function titleFor(item) {
  const name = asText(item.filename);
  if (item.kind === "watcher_error") return "Folder check failed";
  if (item.kind === "quarantine") return name ? `${name} is held` : "A file is held";
  if (item.kind === "flagged") return name ? `${name} needs a look` : "A scan needs a look";
  if (item.kind === "blocked") return name ? `${name} was blocked` : "A scan was blocked";
  if (item.kind === "failed") return name ? `${name} could not be checked` : "A check failed";
  return name || "Needs a look";
}
