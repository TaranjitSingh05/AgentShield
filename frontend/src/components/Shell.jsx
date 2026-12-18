import { useLastScanId } from "../hooks/useLastScanId.js";

const LINKS = [
  { name: "overview", hash: "#/", label: "Overview" },
  { name: "scan", hash: "#/scan", label: "Document scanner" },
  { name: "report", hash: "#/report", label: "Threat report" },
  { name: "history", hash: "#/history", label: "Scan history" },
  { name: "research", hash: "#/research", label: "Research comparison" },
  { name: "settings", hash: "#/settings", label: "Settings" },
];

export function Shell({ route, children }) {
  const lastId = useLastScanId();
  return (
    <div className="shell">
      <nav className="nav" aria-label="Dashboard">
        <p className="brand">
          AgentShield
          <small>Document scan dashboard</small>
        </p>
        {LINKS.map((link) => {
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
