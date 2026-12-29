from __future__ import annotations

import os
from pathlib import Path

from security_engine.extraction.formats import ALLOWED_SUFFIXES as ALLOWED_SUFFIXES

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_INSTANCE_DIR = BACKEND_DIR / "instance"

API_KEY_ENV = "AGENTSHIELD_API_KEY"
BIND_HOST = "127.0.0.1"
DEFAULT_PORT = 5000

# Align with security_engine.extraction.DEFAULT_MAX_BYTES; enforce at the API too.
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_TEXT_CHARS = 500_000

VALID_STRATEGIES = frozenset({"weighted", "either_confident"})


def load_api_key(*, required: bool) -> str:
    key = os.environ.get(API_KEY_ENV, "").strip()
    if required and not key:
        raise RuntimeError(
            f"{API_KEY_ENV} must be set to a non-empty secret before starting the API."
        )
    return key


def instance_dir() -> Path:
    """Directory for the scan database.

    The desktop shell sets ``AGENTSHIELD_INSTANCE_DIR`` to a writable per-user
    folder. A packaged install directory is not a safe place for that file.
    """

    override = os.environ.get("AGENTSHIELD_INSTANCE_DIR", "").strip()
    if override:
        return Path(override)
    try:
        from agentshield_paths import instance_dir as default_instance_dir

        return default_instance_dir()
    except OSError:
        return DEFAULT_INSTANCE_DIR


def default_database_path() -> Path:
    return instance_dir() / "scans.sqlite"


def default_quarantine_path() -> Path:
    override = os.environ.get("AGENTSHIELD_QUARANTINE_DIR", "").strip()
    if override:
        return Path(override)
    return instance_dir() / "quarantine"
