"""Load the project .env file once, at process startup.

The agent and the Flask API then read keys from the environment only.
This module never logs or returns a variable's value.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / ".env"

# Reported by scripts/check_env.py. Values are never printed.
DEMO_ENV_VARS = (
    "AGENTSHIELD_MODEL_PROVIDER",
    "AGENTSHIELD_MODEL_API_KEY",
    "AGENTSHIELD_MODEL_NAME",
    "AGENTSHIELD_API_KEY",
)

# MODEL_NAME has a provider default. The others must be set for a real demo run.
REQUIRED_DEMO_VARS = (
    "AGENTSHIELD_MODEL_PROVIDER",
    "AGENTSHIELD_MODEL_API_KEY",
    "AGENTSHIELD_API_KEY",
)

_loaded = False


def load_project_env(path: Path | None = None, *, force: bool = False) -> None:
    """Load ``.env`` into the process environment. Does not override existing variables."""

    global _loaded
    if _loaded and not force:
        return
    load_dotenv(path or ENV_PATH, override=False)
    _loaded = True


def presence(value: str | None) -> str:
    """Return ``set`` or ``missing``. The value itself is never returned."""

    if value is None or not str(value).strip():
        return "missing"
    return "set"


def require_demo_environment() -> None:
    """Stop when a required demo variable is missing. The message names variables only."""

    missing = [name for name in REQUIRED_DEMO_VARS if presence(os.environ.get(name)) == "missing"]
    if missing:
        raise RuntimeError(
            "Missing required environment variable(s): " + ", ".join(missing)
        )
    provider = os.environ.get("AGENTSHIELD_MODEL_PROVIDER", "").strip().lower()
    if provider not in {"openai", "anthropic"}:
        raise RuntimeError("AGENTSHIELD_MODEL_PROVIDER must be openai or anthropic.")
