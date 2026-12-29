export function parseHash(hash) {
  const cleaned = String(hash || "").replace(/^#/, "");
  const path = cleaned.split("?")[0];
  const parts = path.split("/").filter(Boolean);
  if (parts.length === 0) return { name: "overview" };
  const head = parts[0];
  if (head === "scan") return { name: "scan" };
  if (head === "history" || head === "activity") return { name: "history" };
  if (head === "setup") return { name: "setup" };
  if (head === "connect") return { name: "connect" };
  if (head === "approvals") return { name: "approvals" };
  if (head === "watched") return { name: "watched" };
  if (head === "quarantine") return { name: "quarantine" };
  if (head === "research") return { name: "advanced", section: "research" };
  if (head === "settings") return { name: "advanced", section: "settings" };
  if (head === "advanced") {
    const section = parts[1] === "research" || parts[1] === "settings" ? parts[1] : "hub";
    return { name: "advanced", section };
  }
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
