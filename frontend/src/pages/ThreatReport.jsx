import { api } from "../domain/api.js";
import { strategyLabel } from "../domain/labels.js";
import { previewFor } from "../domain/previews.js";
import { asText, formatProbability, formatScore, formatWhen, resultPath, stringList } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { DecisionBadge, SeverityBadge, StatusBadge } from "../components/Badge.jsx";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { PlainText } from "../components/PlainText.jsx";

const SUMMARY_LABELS = {
  rules: "Rule detector",
  ml: "ML detector",
};

export function ThreatReport({ scanId }) {
  const version = useSessionVersion();
  const state = useAsync(() => {
    if (!scanId) return Promise.resolve(null);
    try {
      resultPath(scanId);
    } catch (error) {
      return Promise.reject(error);
    }
    return api.result(scanId);
  }, [scanId, version]);

  if (!scanId) {
    return (
      <>
        <h1>Threat report</h1>
        <p>Open a scan from history, or run a document scan, to see what each detector found.</p>
        <p>
          <a href="#/history">Go to scan history</a>
        </p>
      </>
    );
  }

  const report = state.data;
  const preview = previewFor(scanId);

  return (
    <>
      <h1>Threat report</h1>
      {state.loading ? <p role="status">Loading threat report…</p> : null}
      <ErrorNote error={state.error} />
      {report ? (
        <>
          <Disclaimer text={asText(report.disclaimer)} />
          <section className="panel">
            <div className="actions">
              <DecisionBadge decision={report.decision} />
              <StatusBadge status={report.status} />
            </div>
            <dl className="facts">
              <div>
                <dt>Risk score</dt>
                <dd>{formatScore(report.risk_score)}</dd>
              </div>
              <div>
                <dt>Strategy</dt>
                <dd>{strategyLabel(report.strategy)}</dd>
              </div>
              <div>
                <dt>Source</dt>
                <dd>
                  {report.source_type === "file"
                    ? "File"
                    : report.source_type === "text"
                      ? "Text"
                      : report.source_type === "watcher"
                        ? "Watcher"
                        : asText(report.source_type)}
                </dd>
              </div>
              <div>
                <dt>Name</dt>
                <dd>{asText(report.filename) || "Pasted text"}</dd>
              </div>
              <div>
                <dt>Scanned</dt>
                <dd>{formatWhen(report.created_at)}</dd>
              </div>
              <div>
                <dt>Scan id</dt>
                <dd>{asText(report.id)}</dd>
              </div>
              {report.watcher && typeof report.watcher === "object" ? (
                <>
                  <div>
                    <dt>Watcher action</dt>
                    <dd>{asText(report.watcher.action) || "—"}</dd>
                  </div>
                  <div>
                    <dt>Watched path</dt>
                    <dd>{asText(report.watcher.path) || "—"}</dd>
                  </div>
                </>
              ) : null}
            </dl>
            {asText(report.error) ? (
              <p>
                <strong>Scan error: </strong>
                {asText(report.error)}
              </p>
            ) : null}
          </section>
          <section className="panel">
            <h2>Why this decision</h2>
            <ReasonSummary summary={report.reasons_summary} />
          </section>
          <section className="panel">
            <h2>Document text</h2>
            {preview ? (
              <>
                <p className="muted">
                  This is the text from the current browser session, shown as plain text. Stored scan records keep detector findings.
                </p>
                <PlainText value={preview} />
              </>
            ) : (
              <p className="muted">
                Document text from this session is unavailable. Refreshing the page clears it. The report below is the stored detector record.
              </p>
            )}
          </section>
          <ExtractionFacts extraction={report.extraction} />
          <ChunkList chunks={report.chunks} riskiest={report.riskiest_chunk_index} />
        </>
      ) : null}
    </>
  );
}

function ReasonSummary({ summary }) {
  if (!summary || typeof summary !== "object" || Array.isArray(summary)) {
    return <p className="muted">No reason summary was recorded.</p>;
  }
  const entries = Object.entries(summary);
  if (entries.length === 0) return <p className="muted">No reason summary was recorded.</p>;
  return entries.map(([key, reasons]) => (
    <div key={key}>
      <h3>{SUMMARY_LABELS[key] || asText(key) || "Detector"}</h3>
      <ReasonList reasons={reasons} empty="No reasons recorded for this detector." />
    </div>
  ));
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

function ExtractionFacts({ extraction }) {
  if (!extraction || typeof extraction !== "object") {
    return (
      <section className="panel">
        <h2>Extraction</h2>
        <p className="muted">No extraction record was returned.</p>
      </section>
    );
  }
  return (
    <section className="panel">
      <h2>Extraction</h2>
      <dl className="facts">
        <div>
          <dt>Outcome</dt>
          <dd>{asText(extraction.outcome) || "—"}</dd>
        </div>
        <div>
          <dt>Reason</dt>
          <dd>{asText(extraction.reason) || "—"}</dd>
        </div>
        <div>
          <dt>Format</dt>
          <dd>{asText(extraction.format) || "—"}</dd>
        </div>
        <div>
          <dt>Chunks</dt>
          <dd>{formatScore(extraction.chunk_count).replace(/\.0$/, "")}</dd>
        </div>
        <div>
          <dt>Warnings</dt>
          <dd>{formatScore(extraction.warning_count).replace(/\.0$/, "")}</dd>
        </div>
      </dl>
    </section>
  );
}

function ChunkList({ chunks, riskiest }) {
  const list = Array.isArray(chunks) ? chunks : [];
  return (
    <section>
      <h2>Detector findings by chunk</h2>
      {list.length === 0 ? <p className="muted">No chunk findings were returned.</p> : null}
      {list.map((chunk, index) => (
        <article className="panel" key={asText(chunk.chunk_index) || index}>
          <h3>
            Chunk {asText(chunk.chunk_index) || index}
            {chunk.chunk_index === riskiest ? " · Riskiest chunk" : ""}
          </h3>
          <div className="actions">
            <DecisionBadge decision={chunk.decision} />
            <StatusBadge status={chunk.status} />
          </div>
          <p>Chunk risk score: {formatScore(chunk.risk_score)}</p>
          {asText(chunk.error) ? <p>Chunk error: {asText(chunk.error)}</p> : null}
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
      <h3>Rule detector</h3>
      <p>Rule risk score: {formatScore(data.risk_score)}</p>
      <h4>Why the rules fired</h4>
      <ReasonList reasons={data.reasons} empty="No rule reasons recorded." />
      <h4>Matches</h4>
      {matches.length === 0 ? <p className="muted">No rule matches recorded.</p> : null}
      {matches.map((match, index) => (
        <article className="match" key={`${asText(match.rule_id)}-${index}`}>
          <p>
            <strong>{asText(match.rule_id) || "Rule"}</strong>
          </p>
          <p>Category: {asText(match.category) || "—"}</p>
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
      <h3>ML detector</h3>
      <p>Label: {asText(data.label) || "—"}</p>
      <p>Malicious probability: {formatProbability(data.malicious_probability)}</p>
      <p>ML risk score: {formatScore(data.risk_score)}</p>
      <h4>Why the model scored this chunk</h4>
      <ReasonList reasons={data.reasons} empty="No model reasons recorded." />
    </section>
  );
}
