export function initialServiceStatus() {
  return {
    backend: { status: "stopped", detail: "" },
    mcp: { status: "stopped", detail: "" },
  };
}

export function markRunning(kind, status, detail = "") {
  return {
    ...status,
    [kind]: { status: "running", detail: String(detail || "") },
  };
}

export function markStopped(kind, status, detail = "") {
  return {
    ...status,
    [kind]: { status: "stopped", detail: String(detail || "") },
  };
}

export function markError(kind, status, detail) {
  return {
    ...status,
    [kind]: { status: "error", detail: String(detail || "Unexpected error.") },
  };
}