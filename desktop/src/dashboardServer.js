import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const API_PREFIXES = ["/health", "/meta", "/stats", "/results", "/scan", "/research", "/watcher", "/attention"];
const API_METHODS = new Set(["GET", "POST", "HEAD", "OPTIONS", "DELETE", "PATCH"]);
const STATIC_METHODS = new Set(["GET", "HEAD"]);

const CONTENT_TYPES = new Map([
  [".html", "text/html; charset=utf-8"],
  [".js", "text/javascript; charset=utf-8"],
  [".css", "text/css; charset=utf-8"],
  [".json", "application/json; charset=utf-8"],
  [".svg", "image/svg+xml"],
  [".png", "image/png"],
  [".jpg", "image/jpeg"],
  [".jpeg", "image/jpeg"],
  [".webp", "image/webp"],
  [".ico", "image/x-icon"],
  [".woff", "font/woff"],
  [".woff2", "font/woff2"],
  [".map", "application/json; charset=utf-8"],
  [".txt", "text/plain; charset=utf-8"],
]);

const SECURITY_HEADERS = {
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' http://127.0.0.1:* http://localhost:*; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
};

export function isApiPath(pathname) {
  return API_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

function localHostname(hostHeader) {
  if (!hostHeader) return "";
  if (hostHeader.startsWith("[")) {
    const end = hostHeader.indexOf("]");
    return end === -1 ? "" : hostHeader.slice(1, end);
  }
  const colon = hostHeader.lastIndexOf(":");
  return (colon === -1 ? hostHeader : hostHeader.slice(0, colon)).toLowerCase();
}

function isLocalHost(hostHeader) {
  const host = localHostname(hostHeader);
  return host === "127.0.0.1" || host === "localhost";
}

function resolveStatic(root, pathname) {
  let decoded;
  try {
    decoded = decodeURIComponent(pathname);
  } catch {
    return null;
  }
  if (decoded.includes("\0")) return null;
  const relative = decoded.replace(/^[/\\]+/, "");
  const candidate = path.resolve(root, relative);
  const rel = path.relative(root, candidate);
  if (rel.startsWith("..") || path.isAbsolute(rel)) return null;
  return candidate;
}

function sendText(res, status, body, contentType) {
  const payload = Buffer.from(body);
  res.writeHead(status, {
    "Content-Type": contentType,
    "Content-Length": payload.length,
    ...SECURITY_HEADERS,
  });
  res.end(payload);
}

function proxyApi(req, res, { apiPort, apiKey }) {
  const headers = { ...req.headers, host: `127.0.0.1:${apiPort}` };
  delete headers["proxy-connection"];
  const hasKey = Boolean(headers["x-api-key"] || headers.authorization);
  if (!hasKey && apiKey) headers["x-api-key"] = apiKey;
  const upstream = http.request(
    {
      protocol: "http:",
      hostname: "127.0.0.1",
      port: apiPort,
      method: req.method,
      path: req.url,
      headers,
    },
    (up) => {
      const responseHeaders = { ...up.headers };
      delete responseHeaders["x-api-key"];
      delete responseHeaders["proxy-authorization"];
      res.writeHead(up.statusCode || 502, responseHeaders);
      if (req.method === "HEAD") {
        up.resume();
        res.end();
        return;
      }
      up.pipe(res);
    },
  );
  upstream.on("error", () => {
    if (res.headersSent) {
      res.destroy();
      return;
    }
    const body = JSON.stringify({ error: "The API could not be reached.", code: "network" });
    res.writeHead(502, {
      "Content-Type": "application/json; charset=utf-8",
      "Content-Length": Buffer.byteLength(body),
      "Cache-Control": "no-store",
    });
    res.end(body);
  });
  req.on("aborted", () => upstream.destroy());
  req.pipe(upstream);
}

function sendFile(req, res, filePath) {
  let stat;
  try {
    stat = fs.statSync(filePath);
  } catch {
    sendText(res, 404, "Not found.", "text/plain; charset=utf-8");
    return;
  }
  if (!stat.isFile()) {
    sendText(res, 404, "Not found.", "text/plain; charset=utf-8");
    return;
  }
  const type = CONTENT_TYPES.get(path.extname(filePath).toLowerCase()) || "application/octet-stream";
  res.writeHead(200, {
    "Content-Type": type,
    "Content-Length": stat.size,
    "Cache-Control": path.extname(filePath).toLowerCase() === ".html" ? "no-store" : "public, max-age=3600",
    ...SECURITY_HEADERS,
  });
  if (req.method === "HEAD") {
    res.end();
    return;
  }
  fs.createReadStream(filePath).pipe(res);
}

export function createDashboardServer({ dashboardDir, apiPort, apiKey }) {
  if (!Number.isInteger(apiPort) || apiPort < 1 || apiPort > 65535) {
    throw new Error("Invalid API port.");
  }
  const root = fs.realpathSync(dashboardDir);
  const server = http.createServer((req, res) => {
    if (!isLocalHost(req.headers.host)) {
      sendText(res, 403, "Forbidden.", "text/plain; charset=utf-8");
      return;
    }
    let url;
    try {
      url = new URL(req.url || "/", "http://127.0.0.1");
    } catch {
      sendText(res, 400, "Bad request.", "text/plain; charset=utf-8");
      return;
    }
    if (isApiPath(url.pathname)) {
      if (!API_METHODS.has(req.method || "")) {
        sendText(res, 405, "Method not allowed.", "text/plain; charset=utf-8");
        return;
      }
      proxyApi(req, res, { apiPort, apiKey });
      return;
    }
    if (!STATIC_METHODS.has(req.method || "")) {
      sendText(res, 405, "Method not allowed.", "text/plain; charset=utf-8");
      return;
    }
    const requested = url.pathname === "/" ? "/index.html" : url.pathname;
    const filePath = resolveStatic(root, requested);
    if (!filePath) {
      sendText(res, 400, "Bad request.", "text/plain; charset=utf-8");
      return;
    }
    sendFile(req, res, filePath);
  });
  server.requestTimeout = 0;
  server.headersTimeout = 60_000;
  server.listenHost = "127.0.0.1";
  return {
    server,
    listen() {
      return new Promise((resolve, reject) => {
        server.once("error", reject);
        server.listen(0, "127.0.0.1", () => {
          const address = server.address();
          const port = typeof address === "object" && address ? address.port : 0;
          resolve({ port, url: `http://127.0.0.1:${port}/` });
        });
      });
    },
    close() {
      return new Promise((resolve) => {
        server.close(() => resolve());
        server.closeAllConnections?.();
      });
    },
  };
}
