import { Research } from "./Research.jsx";
import { Settings } from "./Settings.jsx";
import { isDesktopApp } from "../domain/desktop.js";
import { exportWrongResultReportsJson, listWrongResultReports } from "../domain/wrongResultFeedback.js";
import { downloadText } from "../domain/reportShare.js";

export function Advanced({ section }) {
  const current = section === "research" || section === "settings" ? section : "hub";
  return (
    <>
      <p className="kicker">For people who want the numbers</p>
      <h1>Advanced</h1>
      <nav className="subnav" aria-label="Advanced">
        <a href="#/advanced" aria-current={current === "hub" ? "page" : undefined}>
          Overview
        </a>
        <a href="#/advanced/research" aria-current={current === "research" ? "page" : undefined}>
          Research comparison
        </a>
        <a href="#/advanced/settings" aria-current={current === "settings" ? "page" : undefined}>
          Settings
        </a>
      </nav>
      {current === "research" ? <Research embedded /> : null}
      {current === "settings" ? <Settings embedded /> : null}
      {current === "hub" ? <Hub /> : null}
    </>
  );
}

function Hub() {
  const wrongCount = listWrongResultReports().length;

  function exportWrongResults() {
    downloadText(
      "agentshield-wrong-results.json",
      exportWrongResultReportsJson(),
      "application/json;charset=utf-8",
    );
  }

  return (
    <div className="card-grid">
      <a className="choice-card" href="#/advanced/settings">
        <h2>Settings</h2>
        <p>API address, session key (browser only), and how the two checkers are combined.</p>
      </a>
      <a className="choice-card" href="#/advanced/research">
        <h2>Research comparison</h2>
        <p>Charts from saved experiment files. They do not re-check your documents.</p>
      </a>
      {isDesktopApp() ? (
        <a className="choice-card" href="#/setup">
          <h2>Setup again</h2>
          <p>Change the folders this PC is allowed to scan, or walk through first-run setup.</p>
        </a>
      ) : null}
      <div className="choice-card">
        <h2>Wrong-result feedback</h2>
        <p>
          {wrongCount
            ? `${wrongCount} local report${wrongCount === 1 ? "" : "s"} saved in this browser.`
            : "No local wrong-result reports yet."}
        </p>
        <button type="button" className="button secondary" onClick={exportWrongResults} disabled={!wrongCount}>
          Export wrong-result reports (JSON)
        </button>
      </div>
    </div>
  );
}
