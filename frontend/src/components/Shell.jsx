import { useEffect, useState } from "react";
import { api } from "../domain/api.js";
import { desktopBridge, isDesktopApp } from "../domain/desktop.js";
import { homeStatus } from "../domain/explain.js";
import { AttentionPanel } from "./AttentionPanel.jsx";
import { HelpPanel } from "./HelpPanel.jsx";
import { Icon } from "./Icon.jsx";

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
  const extra = isDesktopApp() ? DESKTOP : [];

  useEffect(() => {
    let active = true;
    const bridge = desktopBridge();
    async function refresh() {
      try {
        const [health, watcher, services, attention] = await Promise.all([
          api.health(),
          api.watcherStatus().catch(() => null),
          bridge ? bridge.getServiceStatus().catch(() => null) : Promise.resolve(null),
          api.attention().catch(() => null),
        ]);
        if (!active) return;
        setStatus(
          homeStatus({
            health,
            healthError: null,
            services,
            watcher,
            items: attention ? attention.items : undefined,
            flaggedCount: watcher?.flagged_count,
            quarantineCount: watcher?.quarantine_count,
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
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [route.name, busy]);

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

  return (
    <div className="shell">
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
          <button type="button" className="nav-help" onClick={() => setHelpOpen(true)}>
            <Icon name="help" />
            Help
          </button>
        </div>
      </nav>
      <main id="main">
        <div className="page-enter" key={`${route.name}:${route.id || ""}:${route.section || ""}`}>
          {children}
        </div>
      </main>
      <HelpPanel open={helpOpen} onClose={() => setHelpOpen(false)} />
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
  return (
    <a href={link.hash} aria-current={current ? "page" : undefined}>
      <Icon name={link.icon} />
      {link.label}
    </a>
  );
}
