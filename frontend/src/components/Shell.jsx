import { useState } from "react";
import { isDesktopApp } from "../domain/desktop.js";
import { HelpPanel } from "./HelpPanel.jsx";

const PRIMARY = [
  { name: "overview", hash: "#/", label: "Home" },
  { name: "scan", hash: "#/scan", label: "Check a file" },
  { name: "history", hash: "#/history", label: "Activity" },
  { name: "watched", hash: "#/watched", label: "Watched folders" },
  { name: "quarantine", hash: "#/quarantine", label: "Quarantine" },
];

const DESKTOP = [{ name: "connect", hash: "#/connect", label: "Connect AI tools" }];

const MORE = [
  { name: "advanced", hash: "#/advanced", label: "Advanced" },
];

export function Shell({ route, children }) {
  const [helpOpen, setHelpOpen] = useState(false);
  const extra = isDesktopApp() ? DESKTOP : [];
  return (
    <div className="shell">
      <a className="skip" href="#main">
        Skip to content
      </a>
      <nav className="nav" aria-label="Dashboard">
        <p className="brand">
          <span className="brand-mark" aria-hidden="true" />
          <span>
            AgentShield
            <small>Checkpoint for documents</small>
          </span>
        </p>
        {PRIMARY.map((link) => (
          <NavLink key={link.name} link={link} route={route} />
        ))}
        {extra.map((link) => (
          <NavLink key={link.name} link={link} route={route} />
        ))}
        <div className="nav-foot">
          {MORE.map((link) => (
            <NavLink key={link.name} link={link} route={route} />
          ))}
          <button type="button" className="nav-help" onClick={() => setHelpOpen(true)}>
            Help
          </button>
        </div>
      </nav>
      <main id="main">{children}</main>
      <HelpPanel open={helpOpen} onClose={() => setHelpOpen(false)} />
    </div>
  );
}

function NavLink({ link, route }) {
  const current = route.name === link.name;
  return (
    <a href={link.hash} aria-current={current ? "page" : undefined}>
      {link.label}
    </a>
  );
}
