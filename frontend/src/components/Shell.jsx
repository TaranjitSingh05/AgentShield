import { useLastScanId } from "../hooks/useLastScanId.js";
import { isDesktopApp } from "../domain/desktop.js";

const BASE_LINKS = [
  { name: "overview", hash: "#/", label: "Overview" },
  { name: "scan", hash: "#/scan", label: "Document scanner" },
  { name: "report", hash: "#/report", label: "Threat report" },
  { name: "history", hash: "#/history", label: "Scan history" },
  { name: "watched", hash: "#/watched", label: "Watched folders" },
  { name: "quarantine", hash: "#/quarantine", label: "Quarantine" },
  { name: "research", hash: "#/research", label: "Research comparison" },
  { name: "settings", hash: "#/settings", label: "Settings" },
];

const DESKTOP_LINKS = [
  { name: "connect", hash: "#/connect", label: "Connect AI tools" },
  { name: "setup", hash: "#/setup", label: "Setup" },
];

export function Shell({ route, children }) {
  const lastId = useLastScanId();
  const links = isDesktopApp() ? [...BASE_LINKS, ...DESKTOP_LINKS] : BASE_LINKS;
  return (
    <div className="shell">
      <nav className="nav" aria-label="Dashboard">
        <p className="brand">
          AgentShield
          <small>Document scan dashboard</small>
        </p>
        {links.map((link) => {
          const href = link.name === "report" && lastId ? `#/report/${encodeURIComponent(lastId)}` : link.hash;
          const current = route.name === link.name;
          return (
            <a key={link.name} href={href} aria-current={current ? "page" : undefined}>
              {link.label}
            </a>
          );
        })}
      </nav>
      <main>{children}</main>
    </div>
  );
}
