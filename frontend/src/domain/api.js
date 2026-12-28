import { browserSession } from "./session.js";
import { omitSensitive } from "./sanitize.js";
import { buildResultsQuery, resultPath } from "./view.js";

export class ApiError extends Error {
  constructor(message, { status = 0, code = "http_error" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function joinUrl(base, path) {
  if (typeof path !== "string" || !path.startsWith("/")) {
    throw new Error("API path is invalid.");
  }
  const trimmed = String(base || "").trim().replace(/\/+$/, "");
  if (!trimmed) return path;
  let url;
  try {
    url = new URL(trimmed);
  } catch {
    throw new Error("API base URL must be an http or https URL.");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("API base URL must be an http or https URL.");
  }
  if (url.username || url.password) {
    throw new Error("API base URL must not include a username or password.");
  }
  if (url.search || url.hash) {
    throw new Error("API base URL must not include a query or fragment.");
  }
  const prefix = url.pathname.replace(/\/$/, "");
  return `${url.origin}${prefix}${path}`;
}

export function validateBaseUrl(base) {
  joinUrl(base, "/health");
}

export function createClient({ session = browserSession, fetchImpl = globalThis.fetch } = {}) {
  async function request(path, { method = "GET", json, formData } = {}) {
    const current = session.read();
    const headers = {};
    if (current.apiKey) headers["X-API-Key"] = current.apiKey;
    let body;
    if (json !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(json);
    } else if (formData !== undefined) {
      body = formData;
    }
    const url = joinUrl(current.apiBaseUrl, path);
    let response;
    try {
      response = await fetchImpl(url, { method, headers, body });
    } catch {
      throw new ApiError("The API could not be reached.", { status: 0, code: "network" });
    }
    let payload = null;
    const contentType = response.headers?.get?.("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
    }
    if (!response.ok) {
      const message =
        payload && typeof payload.error === "string" ? payload.error : `Request failed (${response.status}).`;
      throw new ApiError(message, {
        status: response.status,
        code: payload && typeof payload.code === "string" ? payload.code : "http_error",
      });
    }
    if (!payload || typeof payload !== "object") {
      throw new ApiError("The API returned an unreadable response.", {
        status: response.status,
        code: "invalid_response",
      });
    }
    return payload;
  }

  return {
    request,
    health: () => request("/health"),
    meta: () => request("/meta"),
    stats: () => request("/stats"),
    comparison: async () => omitSensitive(await request("/research/comparison")),
    listResults: async (filters) => omitSensitive(await request(buildResultsQuery(filters))),
    result: async (id) => omitSensitive(await request(resultPath(id))),
    scanText: async (text, strategy) =>
      omitSensitive(await request("/scan/text", { method: "POST", json: { text, strategy } })),
    scanFile: async (file, strategy) => {
      const formData = new FormData();
      formData.append("file", file);
      if (strategy) formData.append("strategy", strategy);
      return omitSensitive(await request("/scan/file", { method: "POST", formData }));
    },
    watcherStatus: async () => omitSensitive(await request("/watcher/status")),
    listWatchedFolders: async () => omitSensitive(await request("/watcher/folders")),
    addWatchedFolder: async (folderPath) =>
      omitSensitive(await request("/watcher/folders", { method: "POST", json: { path: folderPath } })),
    removeWatchedFolder: async (id) =>
      omitSensitive(await request(`/watcher/folders/${encodeURIComponent(id)}`, { method: "DELETE" })),
    setWatchedFolderEnabled: async (id, enabled) =>
      omitSensitive(
        await request(`/watcher/folders/${encodeURIComponent(id)}`, { method: "PATCH", json: { enabled } }),
      ),
    listFlagged: async () => omitSensitive(await request("/watcher/flagged")),
    listQuarantine: async () => omitSensitive(await request("/watcher/quarantine")),
    restoreQuarantine: async (id) =>
      omitSensitive(await request(`/watcher/quarantine/${encodeURIComponent(id)}/restore`, { method: "POST" })),
    attention: async () => omitSensitive(await request("/attention")),
    reviewAttention: async (kind, id, action = "reviewed") =>
      omitSensitive(await request("/attention/review", { method: "POST", json: { kind, id, action } })),
    reviewAllAttention: async (action = "reviewed") =>
      omitSensitive(await request("/attention/review-all", { method: "POST", json: { action } })),
  };
}

export const api = createClient();
