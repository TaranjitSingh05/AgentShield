"""SSRF-hardened HTTP(S) fetch for MCP (stdlib only; fail closed)."""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urljoin, urlparse

_PLAIN_USER_AGENT = "AgentShieldMCP/0.1 (+local)"
_ALLOWED_SCHEMES = frozenset({"http", "https"})
_DEFAULT_PORT = {"http": 80, "https": 443}
_CONTENT_TYPE_ALLOW_PREFIXES = (
    "text/html",
    "text/plain",
    "application/xhtml+xml",
    "application/json",
)
_MAX_URL_CHARS = 2048
_REDIRECT_STATUS = frozenset({301, 302, 303, 307, 308})


@dataclass(frozen=True)
class UrlFetchLimits:
    timeout_sec: float
    max_bytes: int
    max_redirects: int


@dataclass(frozen=True)
class UrlFetchOk:
    body: bytes
    content_type: str
    final_url: str


@dataclass(frozen=True)
class UrlFetchRefusal:
    reason: str


UrlFetchResult = UrlFetchOk | UrlFetchRefusal


ResolveHostFn = Callable[[str, int], tuple[str, ...]]


def fetch_url_bytes(
    url: str,
    *,
    limits: UrlFetchLimits,
    resolve_host: ResolveHostFn | None = None,
) -> UrlFetchResult:
    """Fetch a URL with redirect validation; no cookies or credentials."""

    resolver = resolve_host or _resolve_host_ips
    current = str(url or "").strip()
    if not current or len(current) > _MAX_URL_CHARS:
        return UrlFetchRefusal("url invalid")

    redirects = 0
    _loop_guard = 0
    while True:
        _loop_guard += 1
        if _loop_guard > limits.max_redirects + 2:
            return UrlFetchRefusal("redirect limit exceeded")

        target = validate_public_http_url(current)
        if isinstance(target, UrlFetchRefusal):
            return target

        try:
            status, headers, body = _request_bytes(
                target,
                limits=limits,
                resolve_host=resolver,
            )
        except TimeoutError:
            return UrlFetchRefusal("fetch timed out")
        except OSError as exc:
            return UrlFetchRefusal(f"fetch failed: {exc.__class__.__name__}")

        if status in _REDIRECT_STATUS:
            if redirects >= limits.max_redirects:
                return UrlFetchRefusal("redirect limit exceeded")
            location = _header_get(headers, "location")
            if not location:
                return UrlFetchRefusal("redirect missing location")
            current = urljoin(target, location.strip())
            redirects += 1
            continue

        if status < 200 or status >= 300:
            return UrlFetchRefusal(f"http status {status}")

        content_type = _header_get(headers, "content-type")
        if not content_type:
            return UrlFetchRefusal("content-type not allowed")
        lowered = content_type.split(";")[0].strip().lower()
        if not any(lowered.startswith(prefix) for prefix in _CONTENT_TYPE_ALLOW_PREFIXES):
            return UrlFetchRefusal("content-type not allowed")

        if len(body) > limits.max_bytes:
            return UrlFetchRefusal("response too large")
        return UrlFetchOk(body=body, content_type=lowered, final_url=target)

    return UrlFetchRefusal("fetch failed")


def validate_public_http_url(url: str) -> str | UrlFetchRefusal:
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme not in _ALLOWED_SCHEMES:
        return UrlFetchRefusal("only http and https URLs are allowed")
    if parsed.username or parsed.password:
        return UrlFetchRefusal("credentials in URL are not allowed")
    host = parsed.hostname
    if not host:
        return UrlFetchRefusal("url missing host")
    host_lower = host.strip().lower().rstrip(".")
    if host_lower.isdigit():
        try:
            packed = int(host_lower, 10)
            if 0 <= packed <= 0xFFFFFFFF:
                if _ip_blocked(ipaddress.ip_address(packed)):
                    return UrlFetchRefusal("local or non-public addresses are not allowed")
        except ValueError:
            pass
        return UrlFetchRefusal("numeric host labels are not allowed")
    if host_lower in {"localhost", "localhost.localdomain"}:
        return UrlFetchRefusal("local addresses are not allowed")
    if host_lower.endswith(".localhost") or host_lower.endswith(".local"):
        return UrlFetchRefusal("local addresses are not allowed")
    literal = _literal_ip(host_lower)
    if literal is not None:
        if _ip_blocked(literal):
            return UrlFetchRefusal("local or non-public addresses are not allowed")
    port = parsed.port or _DEFAULT_PORT[parsed.scheme]
    if port < 1 or port > 65535:
        return UrlFetchRefusal("url invalid")
    path = parsed.path or "/"
    if parsed.params:
        path = f"{path};{parsed.params}"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    rebuilt = f"{parsed.scheme}://{host_lower}"
    if parsed.port:
        rebuilt += f":{parsed.port}"
    rebuilt += path
    return rebuilt


def _request_bytes(
    url: str,
    *,
    limits: UrlFetchLimits,
    resolve_host: ResolveHostFn,
) -> tuple[int, dict[str, str], bytes]:
    parsed = urlparse(url)
    assert parsed.scheme in _ALLOWED_SCHEMES
    host = parsed.hostname or ""
    port = parsed.port or _DEFAULT_PORT[parsed.scheme]
    ips = resolve_host(host, port)
    if not ips:
        raise OSError("host resolution failed")
    for ip_text in ips:
        try:
            ip = ipaddress.ip_address(ip_text)
        except ValueError:
            continue
        if _ip_blocked(ip):
            raise OSError("blocked address")

    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    timeout = limits.timeout_sec
    headers = {
        "User-Agent": _PLAIN_USER_AGENT,
        "Accept": "text/html,text/plain,application/xhtml+xml,application/json;q=0.9",
        "Connection": "close",
    }

    connect_host = ips[0]
    if parsed.scheme == "https":
        context = ssl.create_default_context()
        raw_sock = socket.create_connection((connect_host, port), timeout=timeout)
        ssl_sock = context.wrap_socket(raw_sock, server_hostname=host)
        conn = http.client.HTTPSConnection(host, port, timeout=timeout, context=context)
        conn.sock = ssl_sock
    else:
        conn = http.client.HTTPConnection(connect_host, port, timeout=timeout)
        headers["Host"] = host

    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        status = int(response.status)
        resp_headers = {k.lower(): v for k, v in response.getheaders()}
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = response.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > limits.max_bytes:
                raise TimeoutError("response too large")
            chunks.append(chunk)
        return status, resp_headers, b"".join(chunks)
    finally:
        conn.close()


def _resolve_host_ips(host: str, port: int) -> tuple[str, ...]:
    del port
    literal = _literal_ip(host.strip().lower())
    if literal is not None:
        return (str(literal),)
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError:
        return ()
    ips: list[str] = []
    seen: set[str] = set()
    for _family, _kind, _proto, _canon, sockaddr in infos:
        ip_text = sockaddr[0]
        if ip_text in seen:
            continue
        seen.add(ip_text)
        try:
            ip = ipaddress.ip_address(ip_text)
        except ValueError:
            continue
        if _ip_blocked(ip):
            return ()
        ips.append(str(ip))
    return tuple(ips)


def _literal_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def _ip_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_multicast:
        return True
    if ip.is_reserved or ip.is_unspecified:
        return True
    if isinstance(ip, ipaddress.IPv4Address):
        if ip in ipaddress.IPv4Network("0.0.0.0/8"):
            return True
        if ip in ipaddress.IPv4Network("169.254.0.0/16"):
            return True
        if ip in ipaddress.IPv4Network("100.64.0.0/10"):  # CGNAT
            return True
    if isinstance(ip, ipaddress.IPv6Address):
        if ip in ipaddress.IPv6Network("::/128"):
            return True
        if ip in ipaddress.IPv6Network("fc00::/7"):
            return True
    return False


def _header_get(headers: dict[str, str], name: str) -> str:
    return str(headers.get(name.lower(), "") or "").strip()


def extract_visible_and_hidden_text(data: bytes, *, content_type: str) -> str | None:
    """Turn response bytes into text for scanning (includes hidden HTML spans)."""

    if not data:
        return None
    lowered = content_type.lower()
    if lowered.startswith("text/plain") or lowered.startswith("application/json"):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
        return text.strip() or None
    if lowered.startswith("text/html") or lowered.startswith("application/xhtml"):
        from security_engine.extraction.chunking import segments_to_full_text
        from security_engine.extraction.html import extract_html_bytes
        from security_engine.extraction.types import ScanOutcome

        extraction = extract_html_bytes(data)
        if extraction.outcome != ScanOutcome.OK:
            return None
        text, _mapping = segments_to_full_text(extraction.segments)
        return text.strip() or None
    return None


def audit_url_label(url: str) -> str:
    """Safe short label for audit rows (no credentials)."""

    parsed = urlparse(str(url or "").strip())
    host = (parsed.hostname or "-").lower()
    path = parsed.path or "/"
    if len(path) > 120:
        path = path[:117] + "…"
    label = f"{parsed.scheme}://{host}{path}" if parsed.scheme else host
    return label[:256]