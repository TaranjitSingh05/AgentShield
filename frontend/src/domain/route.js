export function parseHash(hash) {
  const cleaned = String(hash || "").replace(/^#/, "");
  const path = cleaned.split("?")[0];
  const parts = path.split("/").filter(Boolean);
  if (parts.length === 0) return { name: "overview" };
  const head = parts[0];
  if (head === "scan") return { name: "scan" };
  if (head === "history") return { name: "history" };
  if (head === "research") return { name: "research" };
  if (head === "settings") return { name: "settings" };
  if (head === "setup") return { name: "setup" };
  if (head === "connect") return { name: "connect" };
  if (head === "watched") return { name: "watched" };
  if (head === "quarantine") return { name: "quarantine" };
  if (head === "report") {
    let id = "";
    try {
      id = decodeURIComponent(parts[1] || "");
    } catch {
      id = "";
    }
    return { name: "report", id };
  }
  return { name: "overview" };
}

export function openRoute(hash) {
  window.location.hash = hash;
}
