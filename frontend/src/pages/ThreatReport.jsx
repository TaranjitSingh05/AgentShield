import { api } from "../domain/api.js";
import { previewFor } from "../domain/previews.js";
import { resultPath } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { EmptyState } from "../components/EmptyState.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";
import { ResultCard } from "../components/ResultCard.jsx";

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
        <header className="page-head">
          <p className="kicker">Result</p>
          <h1>Check result</h1>
        </header>
        <EmptyState
          title="No result selected"
          body="Open a row in Activity, or check a file, to see what happened and what to do next."
          action={<a className="button" href="#/history">Open Activity</a>}
        />
      </>
    );
  }

  const preview = previewFor(scanId);

  return (
    <>
      <header className="page-head">
        <p className="kicker">Result</p>
        <h1>Check result</h1>
      </header>
      {state.loading ? <p role="status">Loading this result…</p> : null}
      <ErrorNote error={state.error} />
      {state.data ? <ResultCard report={state.data} preview={preview} /> : null}
    </>
  );
}
