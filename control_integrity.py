"""HMAC integrity for AgentShield control files (desktop signs; guards verify)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any, Mapping

CONTROL_SECRET_FILE_ENV = "AGENTSHIELD_CONTROL_SECRET_FILE"
CONTROL_SECRET_BASENAME = "control_secret"
SIGNED_ENVELOPE_VERSION = 1
SIGNATURE_FIELD = "mac"
PAYLOAD_FIELD = "payload"

MAX_PAUSE_DURATION_MS = 60 * 60 * 1000  # 1 hour


def control_secret_path(environ: Mapping[str, str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    explicit = str(env.get(CONTROL_SECRET_FILE_ENV, "")).strip()
    if explicit:
        return Path(explicit)
    from protection_pause import pause_file_path

    pause = pause_file_path(environ)
    if pause is None:
        return None
    return pause.parent / CONTROL_SECRET_BASENAME


def read_control_secret(environ: Mapping[str, str] | None = None) -> bytes | None:
    path = control_secret_path(environ)
    if path is None or not path.is_file():
        return None
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            secret = str(parsed.get("secret") or "").strip()
            if secret:
                return secret.encode("utf-8")
    except json.JSONDecodeError:
        pass
    return text.encode("utf-8")


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sign_payload(payload: Mapping[str, Any], secret: bytes) -> str:
    digest = hmac.new(secret, canonical_json_bytes(dict(payload)), hashlib.sha256).hexdigest()
    return digest


def verify_payload_mac(payload: Mapping[str, Any], mac: str, secret: bytes) -> bool:
    if not mac or not secret:
        return False
    expected = sign_payload(payload, secret)
    return hmac.compare_digest(expected, str(mac).strip().lower())


def build_signed_envelope(payload: Mapping[str, Any], secret: bytes) -> dict[str, Any]:
    body = dict(payload)
    mac = sign_payload(body, secret)
    return {PAYLOAD_FIELD: body, SIGNATURE_FIELD: mac, "version": SIGNED_ENVELOPE_VERSION}


def read_signed_envelope(
    path: Path,
    *,
    environ: Mapping[str, str] | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """Return (payload, error_reason). payload is None when verification fails."""

    secret = read_control_secret(environ)
    if secret is None:
        return None, "control secret unavailable"
    if not path.is_file():
        return None, "missing"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, "unreadable"
    if not isinstance(raw, dict):
        return None, "malformed"
    payload = raw.get(PAYLOAD_FIELD)
    mac = raw.get(SIGNATURE_FIELD)
    if not isinstance(payload, dict) or not isinstance(mac, str):
        return None, "unsigned"
    if not verify_payload_mac(payload, mac, secret):
        return None, "bad signature"
    return payload, ""


def sign_response_entry(entry: Mapping[str, Any], secret: bytes) -> dict[str, Any]:
    """Attach a MAC to an approval response (desktop only)."""

    unsigned = {k: v for k, v in entry.items() if k != SIGNATURE_FIELD}
    signed = dict(unsigned)
    signed[SIGNATURE_FIELD] = sign_payload(unsigned, secret)
    return signed


def verify_response_entry(entry: Mapping[str, Any], secret: bytes) -> bool:
    if not isinstance(entry, dict):
        return False
    mac = entry.get(SIGNATURE_FIELD)
    if not isinstance(mac, str):
        return False
    unsigned = {k: v for k, v in entry.items() if k != SIGNATURE_FIELD}
    return verify_payload_mac(unsigned, mac, secret)