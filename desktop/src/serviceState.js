export function initialServiceStatus() {
  return {
    backend: { status: "stopped", detail: "" },
    mcp: emptyMcpStatus("checking", "Checking MCP guard…"),
  };
}

function emptyMcpStatus(status, detail, extra = {}) {
  return {
    status,
    detail: String(detail || ""),
    lastConnectedAt: null,
    recentScans: [],
    checks: {},
    ...extra,
  };
}

function mergeMcp(kind, status, statusName, detail, extra = {}) {
  const previous = status[kind] && typeof status[kind] === "object" ? status[kind] : {};
  return {
    ...status,
    [kind]: {
      ...emptyMcpStatus(statusName, detail),
      ...previous,
      status: statusName,
      detail: String(detail || ""),
      ...extra,
    },
  };
}

export function markRunning(kind, status, detail = "") {
  if (kind === "mcp") return mergeMcp(kind, status, "running", detail);
  return {
    ...status,
    [kind]: { status: "running", detail: String(detail || "") },
  };
}

export function markReady(kind, status, detail = "", extra = {}) {
  if (kind !== "mcp") {
    return {
      ...status,
      [kind]: { status: "ready", detail: String(detail || "") },
    };
  }
  return mergeMcp(kind, status, "ready", detail, extra);
}

export function markChecking(kind, status, detail = "") {
  if (kind !== "mcp") {
    return {
      ...status,
      [kind]: { status: "checking", detail: String(detail || "") },
    };
  }
  return mergeMcp(kind, status, "checking", detail);
}

export function markStopped(kind, status, detail = "") {
  if (kind === "mcp") return mergeMcp(kind, status, "stopped", detail);
  return {
    ...status,
    [kind]: { status: "stopped", detail: String(detail || "") },
  };
}

export function markError(kind, status, detail, extra = {}) {
  if (kind === "mcp") {
    return mergeMcp(kind, status, "error", detail, extra);
  }
  return {
    ...status,
    [kind]: { status: "error", detail: String(detail || "Unexpected error.") },
  };
}