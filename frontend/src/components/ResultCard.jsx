import { DecisionMark } from "./DecisionMark.jsx";
import { DecisionArt } from "./DecisionArt.jsx";
import { DetailsToggle } from "./DetailsToggle.jsx";
import { ShareActions } from "./ShareActions.jsx";
import { WrongResultButton } from "./WrongResultButton.jsx";
import { SeverityBadge, StatusBadge } from "./Badge.jsx";
import { PlainText } from "./PlainText.jsx";
import { plainCategory } from "../domain/homeCharts.js";
import {
  detectorPlain,
  evidenceQuotes,
  highlightSegments,
  jargonLabel,
  recommendation,
  whatHappened,
  whatToDoNow,
  whySentences,
} from "../domain/explain.js";
import { strategyLabel } from "../domain/labels.js";
import { asText, formatProbability, formatScore, formatWhen, stringList } from "../domain/view.js";

export function ResultCard({ report, preview = "", compact = false }) {
  if (!report) return null;
  const rec = recommendation(report.decision, report.status);
  const nextStep = whatToDoNow(report.decision, report.status);
  const why = whySentences(report);
  const quotes = evidenceQuotes(report);
  const segments = highlightSegments(preview, quotes);
  const tone = report.status === "failed" ? "block" : report.decision;

  return (
    <article className="result-card" data-decision={report.decision || "unknown"}>
      <header className="result-head">
        <DecisionArt decision={report.decision} status={report.status} />
        <div>
          <DecisionMark decision={report.decision} status={report.status} size="lg" />
          <h2 className="result-title">{whatHappened(report)}</h2>
          <p className="muted result-meta">
            {displaySource(report)}
            {formatWhen(report.created_at) ? ` · ${formatWhen(report.created_at)}` : ""}
          </p>
        </div>
      </header>

      <section className="result-why">
        <h3>Why</h3>
        {why.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </section>

      <section className="result-evidence">
        {quotes.length ? <h3>What stood out</h3> : null}
        {quotes.map((item, index) => (
          <blockquote className="evidence" key={`${item.ruleId}-${item.text}`}>
            <p className="evidence-kicker">
              Triggering wording {quotes.length > 1 ? index + 1 : ""}
              {item.category ? ` · ${plainCategory(item.category)}` : ""}
            </p>
            <p>
              <mark>{item.text}</mark>
            </p>
          </blockquote>
        ))}
        {!quotes.length && report.decision !== "allow" ? (
          <p className="muted">The stored record does not include the original wording. The reason above is what AgentShield wrote down.</p>
        ) : null}
        {preview ? (
          <div className="preview-block annotated-preview">
            <p className="evidence-kicker">Text from this session</p>
            <p className="muted">Highlighted parts are the wording that stood out. This text is cleared if you refresh.</p>
            {segments.length > 1 ? (
              <pre className="plain-text highlight-text">
                {segments.map((part, index) =>
                  part.highlight ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>,
                )}
              </pre>
            ) : (
              <PlainText value={preview} />
            )}
          </div>
        ) : null}
      </section>

      <section className="recommend" data-tone={tone}>
        <h3>What to do now</h3>
        <p className="recommend-title">{nextStep.line}</p>
        <p>{nextStep.detail}</p>
      </section>

      <WrongResultButton report={report} />
      <ShareActions detail={report} preview={preview} />

      {compact ? null : (
        <DetailsToggle title="Show details">
          <TechnicalDetails report={report} />
        </DetailsToggle>
      )}
    </article>
  );
}

function displaySource(report) {
  const name = asText(report.filename);
  if (name) return name;
  if (report.source_type === "text") return "Pasted text";
  if (report.source_type === "watcher") return "Watched folder";
  return "Document";
}

function TechnicalDetails({ report }) {
  return (
    <>
      <p className="muted">{jargonLabel("risk score")}</p>
      <dl className="facts">
        <div>
          <dt>How strongly the checkpoint reacted</dt>
          <dd>
            {formatScore(report.risk_score)} <span className="muted">(risk score)</span>
          </dd>
        </div>
        <div>
          <dt>How checkers were combined</dt>
          <dd>
            {strategyLabel(report.strategy)} <span className="muted">(strategy)</span>
          </dd>
        </div>
        <div>
          <dt>Check status</dt>
          <dd>
            <StatusBadge status={report.status} />
          </dd>
        </div>
        <div>
          <dt>Scan id</dt>
          <dd className="mono">{asText(report.id) || "—"}</dd>
        </div>
      </dl>
      {asText(report.error) ? (
        <p>
          <strong>Recorded error: </strong>
          {asText(report.error)}
        </p>
      ) : null}
      <ExtractionFacts extraction={report.extraction} />
      <ChunkList chunks={report.chunks} riskiest={report.riskiest_chunk_index} />
    </>
  );
}

function ExtractionFacts({ extraction }) {
  if (!extraction || typeof extraction !== "object") return null;
  return (
    <section>
      <h4>How the file was read</h4>
      <dl className="facts">
        <div>
          <dt>Outcome</dt>
          <dd>{asText(extraction.outcome) || "—"}</dd>
        </div>
        <div>
          <dt>Format</dt>
          <dd>{asText(extraction.format) || "—"}</dd>
        </div>
        <div>
          <dt>Sections checked</dt>
          <dd>
            {formatScore(extraction.chunk_count).replace(/\.0$/, "")} <span className="muted">(chunks)</span>
          </dd>
        </div>
      </dl>
    </section>
  );
}

function ChunkList({ chunks, riskiest }) {
  const list = Array.isArray(chunks) ? chunks : [];
  if (list.length === 0) return <p className="muted">No section-level findings were stored.</p>;
  return (
    <section>
      <h4>Findings by section</h4>
      <p className="muted">{jargonLabel("chunk")}</p>
      {list.map((chunk, index) => (
        <article className="panel nested" key={asText(chunk.chunk_index) || index}>
          <h5>
            Section {asText(chunk.chunk_index) || index}
            {chunk.chunk_index === riskiest ? " · strongest reaction" : ""}
          </h5>
          <div className="actions">
            <DecisionMark decision={chunk.decision} status={chunk.status} />
          </div>
          <p>
            Reaction: {formatScore(chunk.risk_score)} <span className="muted">(risk score)</span>
          </p>
          <div className="split">
            <RuleFindings rules={chunk.rules} />
            <MlFindings ml={chunk.ml} />
          </div>
        </article>
      ))}
    </section>
  );
}

function RuleFindings({ rules }) {
  const data = rules && typeof rules === "object" ? rules : {};
  const matches = Array.isArray(data.matches) ? data.matches : [];
  return (
    <section>
      <h5>{detectorPlain("rules")}</h5>
      <p>Reaction: {formatScore(data.risk_score)}</p>
      <ReasonList reasons={data.reasons} empty="No pattern reasons recorded." />
      {matches.map((match, index) => (
        <article className="match" key={`${asText(match.rule_id)}-${index}`}>
          <p>
            <strong className="mono">{asText(match.rule_id) || "Rule"}</strong>
          </p>
          <p>{asText(match.category) || "—"}</p>
          <SeverityBadge severity={match.severity} />
          <p>{asText(match.explanation) || "No explanation recorded."}</p>
        </article>
      ))}
    </section>
  );
}

function MlFindings({ ml }) {
  const data = ml && typeof ml === "object" ? ml : {};
  return (
    <section>
      <h5>{detectorPlain("ml")}</h5>
      <p>Label: {asText(data.label) || "—"}</p>
      <p>
        How attack-like it looked: {formatProbability(data.malicious_probability)}{" "}
        <span className="muted">(malicious probability)</span>
      </p>
      <p className="muted">{jargonLabel("malicious probability")}</p>
      <p className="muted">{jargonLabel("SVM")}</p>
      <ReasonList reasons={data.reasons} empty="No model reasons recorded." />
    </section>
  );
}

function ReasonList({ reasons, empty }) {
  const items = stringList(reasons);
  if (items.length === 0) return <p className="muted">{empty}</p>;
  return (
    <ul>
      {items.map((reason, index) => (
        <li key={`${index}-${reason}`}>{reason}</li>
      ))}
    </ul>
  );
}
