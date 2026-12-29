import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge, isDesktopApp } from "../domain/desktop.js";
import { homeStatus } from "../domain/explain.js";
import { AttentionPanel } from "./AttentionPanel.jsx";
import { HelpPanel } from "./HelpPanel.jsx";
import { Icon } from "./Icon.jsx";
import { PauseBanner } from "./PauseBanner.jsx";
import { ProductTour } from "./ProductTour.jsx";

const PRIMARY = [
  { name: "overview", hash: "#/", label: "Home", icon: "home" },
  { name: "scan", hash: "#/scan", label: "Check a file", icon: "scan" },
  { name: "history", hash: "#/history", label: "Activity", icon: "activity" },
];

const WATCH = [
  { name: "watched", hash: "#/watched", label: "Watched folders", icon: "folder" },
  { name: "quarantine", hash: "#/quarantine", label: "Quarantine", icon: "quarantine" },
];

const DESKTOP = [
  { name: "approvals", hash: "#/approvals", label: "Approvals", icon: "alert" },
  { name: "connect", hash: "#/connect", label: "Connect AI tools", icon: "connect" },
];

const MORE = [{ name: "advanced", hash: "#/advanced", label: "Advanced", icon: "advanced" }];

export function Shell({ route, children }) {
  const [helpOpen, setHelpOpen] = useState(false);
  const [attentionOpen, setAttentionOpen] = useState(false);
  const [status, setStatus] = useState(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [pauseSummary, setPauseSummary] = useState(null);
  const [pauseBusy, setPauseBusy] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);
  const [tourStep, setTourStep] = useState(0);
  const extra = isDesktopApp() ? DESKTOP : [];

  useEffect(() => {
    let active = true;
    const bridge = desktopBridge();
    async function refresh() {
      try {
        const [health, watcher, services, attention, pauseState] = await Promise.all([
          api.health(),
          api.watcherStatus().catch(() => null),
          bridge ? bridge.getServiceStatus().catch(() => null) : Promise.resolve(null),
          api.attention().catch(() => null),
          bridge ? bridge.getProtectionPause().catch(() => null) : Promise.resolve(null),
        ]);
        if (!active) return;
        const pause = pauseState?.summary;
        if (pause) setPauseSummary(pause);
        setStatus(
          homeStatus({
            health,
            healthError: null,
            services,
            watcher,
            items: attention ? attention.items : undefined,
            flaggedCount: watcher?.flagged_count,
            quarantineCount: watcher?.quarantine_count,
            protectionPaused: Boolean(pause?.paused),
            protectionPauseCaption: pause?.caption || "",
          }),
        );
      } catch (error) {
        if (!active) return;
        setStatus(
          homeStatus({
            health: null,
            healthError: error,
            services: null,
            watcher: null,
            items: [],
          }),
        );
      }
    }
    refresh();
    const timer = window.setInterval(refresh, 8000);
    const offPause =
      bridge?.onProtectionChanged?.(() => {
        bridge.getProtectionPause().then((payload) => {
          if (!active) return;
          if (payload?.summary) setPauseSummary(payload.summary);
        });
      }) || (() => {});
    return () => {
      active = false;
      window.clearInterval(timer);
      offPause();
    };
  }, [route.name, busy]);

  useEffect(() => {
    const bridge = desktopBridge();
    if (!bridge) return undefined;
    let active = true;
    bridge.getSetupState().then((state) => {
      if (!active) return;
      if (state?.protectionPauseSummary) setPauseSummary(state.protectionPauseSummary);
      if (state?.setupComplete && state.tourComplete !== true) {
        setTourOpen(true);
        setTourStep(0);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  async function resumeProtection() {
    const bridge = desktopBridge();
    if (!bridge) return;
    setPauseBusy(true);
    try {
      const result = await bridge.resumeProtection();
      if (result?.summary) setPauseSummary(result.summary);
    } finally {
      setPauseBusy(false);
    }
  }

  async function finishTour() {
    setTourOpen(false);
    const bridge = desktopBridge();
    if (bridge) await bridge.setTourComplete(true).catch(() => {});
  }

  function startTour() {
    setTourStep(0);
    setTourOpen(true);
  }

  async function reviewItem(kind, id, action) {
    setBusy(true);
    setActionError(null);
    try {
      const payload = await api.reviewAttention(kind, id, action);
      applyAttention(payload);
    } catch (error) {
      setActionError(error);
    } finally {
      setBusy(false);
    }
  }

  async function reviewAll() {
    setBusy(true);
    setActionError(null);
    try {
      const payload = await api.reviewAllAttention("reviewed");
      applyAttention(payload);
    } catch (error) {
      setActionError(error);
    } finally {
      setBusy(false);
    }
  }

  function applyAttention(payload) {
    setStatus((current) => {
      if (current && current.key === "stopped") return current;
      return homeStatus({
        health: { status: "ok" },
        items: payload.items,
      });
    });
  }

  const shellPaused = Boolean(pauseSummary?.paused) || status?.key === "paused";

  return (
    <div className={shellPaused ? "shell shell-paused" : "shell"}>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <nav className="nav" aria-label="Dashboard">
        <p className="brand">
          <span className="brand-logo" aria-hidden="true">
            <span className="brand-mark" />
          </span>
          <span>
            AgentShield
            <small>Checkpoint for documents</small>
          </span>
        </p>
        <p className="nav-group">Daily</p>
        {PRIMARY.map((link) => (
          <NavLink key={link.name} link={link} route={route} />
        ))}
        <p className="nav-group">Watching</p>
        {WATCH.map((link) => (
          <NavLink key={link.name} link={link} route={route} />
        ))}
        {extra.length ? <p className="nav-group">Tools</p> : null}
        {extra.map((link) => (
          <NavLink key={link.name} link={link} route={route} />
        ))}
        <div className="nav-foot">
          {status ? (
            <button
              type="button"
              className={`nav-status nav-status-${status.key}`}
              data-tour="status"
              onClick={() => setAttentionOpen(true)}
              aria-haspopup="dialog"
              aria-expanded={attentionOpen}
            >
              <span className="nav-status-dot" aria-hidden="true" />
              <span>
                <strong>{status.title}</strong>
                <small>{status.caption}</small>
              </span>
            </button>
          ) : (
            <p className="nav-status">
              <span className="nav-status-dot" aria-hidden="true" />
              <span>
                <strong>Checking status</strong>
                <small>One moment</small>
              </span>
            </p>
          )}
          {MORE.map((link) => (
            <NavLink key={link.name} link={link} route={route} />
          ))}
          <button type="button" className="nav-help" data-tour="nav-help" onClick={() => setHelpOpen(true)}>
            <Icon name="help" />
            Help
          </button>
        </div>
      </nav>
      <main id="main">
        <PauseBanner summary={pauseSummary} busy={pauseBusy} onResume={resumeProtection} />
        <div className="page-enter" key={`${route.name}:${route.id || ""}:${route.section || ""}`}>
          {children}
        </div>
      </main>
      <HelpPanel open={helpOpen} onClose={() => setHelpOpen(false)} onStartTour={startTour} />
      <ProductTour
        active={tourOpen}
        stepIndex={tourStep}
        onStep={setTourStep}
        onSkip={finishTour}
        onFinish={finishTour}
      />
      <AttentionPanel
        open={attentionOpen}
        status={status}
        busy={busy}
        error={actionError}
        onClose={() => setAttentionOpen(false)}
        onReview={reviewItem}
        onReviewAll={reviewAll}
      />
    </div>
  );
}

function NavLink({ link, route }) {
  const current =
    route.name === link.name ||
    (link.name === "advanced" && ["research", "settings"].includes(route.name));
  const tourId =
    link.name === "scan" ? "nav-scan" : link.name === "history" ? "nav-activity" : undefined;
  return (
    <a href={link.hash} aria-current={current ? "page" : undefined} data-tour={tourId}>
      <Icon name={link.icon} />
      {link.label}
    </a>
  );
}
