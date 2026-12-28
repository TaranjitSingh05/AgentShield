import { EmptyArt } from "./EmptyArt.jsx";

export function EmptyState({ title, body, action, kind = "generic" }) {
  return (
    <div className="empty">
      <EmptyArt kind={kind} />
      <p className="empty-title">{title}</p>
      <p className="muted">{body}</p>
      {action ? <div className="empty-action">{action}</div> : null}
    </div>
  );
}
