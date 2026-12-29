import { glossary } from "../domain/explain.js";

export function HelpPanel({ open, onClose, onStartTour }) {
  if (!open) return null;
  return (
    <div className="help-overlay">
      <button type="button" className="help-backdrop" aria-label="Close help" onClick={onClose} />
      <aside className="help-panel" role="dialog" aria-labelledby="help-title" aria-modal="true">
        <div className="help-bar">
          <h2 id="help-title">Help</h2>
          <button type="button" className="secondary" onClick={onClose}>
            Close
          </button>
        </div>
        <p>
          AgentShield is a checkpoint for documents on this PC. It can allow, flag, or block a file before an AI
          assistant reads it. It reduces risk. Detection is not guaranteed.
        </p>
        {glossary().map((item) => (
          <section key={item.term}>
            <h3>{item.term}</h3>
            <p>{item.body}</p>
          </section>
        ))}
        {onStartTour ? (
          <section>
            <h3>Dashboard tour</h3>
            <p>Walk through the main controls in a few short steps.</p>
            <button type="button" onClick={() => { onClose(); onStartTour(); }}>
              Show tour
            </button>
          </section>
        ) : null}
        <section>
          <h3>Words you might see in details</h3>
          <dl className="glossary">
            <div>
              <dt>Risk score</dt>
              <dd>How strongly the checkpoint reacted, from 0 to 100.</dd>
            </div>
            <div>
              <dt>Malicious probability</dt>
              <dd>How much the language checker thought the writing looked like an attack.</dd>
            </div>
            <div>
              <dt>Chunk</dt>
              <dd>A section of a long document.</dd>
            </div>
            <div>
              <dt>SVM</dt>
              <dd>One of the statistical language checkers.</dd>
            </div>
          </dl>
        </section>
      </aside>
    </div>
  );
}
