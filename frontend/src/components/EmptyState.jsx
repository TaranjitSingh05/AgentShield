export function EmptyState({ title, body, action }) {
  return (
    <div className="empty">
      <p className="empty-title">{title}</p>
      <p className="muted">{body}</p>
      {action || null}
    </div>
  );
}
