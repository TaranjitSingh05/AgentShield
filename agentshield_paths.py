"""Fixed per-user data directory for AgentShield control files (no path env for agents)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Mapping

APP_NAME = "AgentShield"
USER_DATA_DIR_ENV = "AGENTSHIELD_USER_DATA_DIR"

_CONTROL_SECRET_BASENAME = "control_secret"

# Environment keys safe to pass to MCP / Claude Code hook subprocesses.
AGENT_VISIBLE_ENV_VARS = frozenset(
    {
        "PYTHONUNBUFFERED",
        "PYTHONPATH",
        "PYTHONNOUSERSITE",
        "AGENTSHIELD_APPROVED_DIRS",
        "AGENTSHIELD_SCAN_TIMEOUT",
        "AGENTSHIELD_FLAG_REQUIRES_APPROVAL",
        "AGENTSHIELD_MAX_FILE_BYTES",
        "AGENTSHIELD_MCP_MAX_TOOL_RESULT_CHARS",
        "AGENTSHIELD_MCP_MAX_CONCURRENT_SCANS",
        "AGENTSHIELD_MCP_MAX_LIST_FILES",
        "AGENTSHIELD_MCP_URL_FETCH_ENABLED",
        "AGENTSHIELD_MCP_URL_FETCH_MAX_BYTES",
        "AGENTSHIELD_MCP_URL_FETCH_TIMEOUT",
        "AGENTSHIELD_MCP_URL_FETCH_MAX_REDIRECTS",
        "AGENTSHIELD_MCP_CLIENT_ID",
    }
)

_CONTROL_PATH_ENV_VARS = frozenset(
    {
        USER_DATA_DIR_ENV,
        "AGENTSHIELD_PROTECTION_PAUSE_FILE",
        "AGENTSHIELD_ACTION_GUARD_POLICY_FILE",
        "AGENTSHIELD_ACTION_DENYLIST_FILE",
        "AGENTSHIELD_ACTION_APPROVALS_FILE",
        "AGENTSHIELD_HOOK_STATE_DIR",
        "AGENTSHIELD_USER_CONFIG_FILE",
        "AGENTSHIELD_APPROVED_DIRS_SNAPSHOT",
        "AGENTSHIELD_INSTANCE_DIR",
        "AGENTSHIELD_MCP_AUDIT_LOG",
        "AGENTSHIELD_MCP_SESSION_LOG",
        "AGENTSHIELD_CONTROL_SECRET_FILE",
    }
)

_CONTROL_BASENAMES = frozenset(
    {
        _CONTROL_SECRET_BASENAME,
        "credentials.json",
        "protection_pause.json",
        "config.json",
        "action_guard_policy.json",
        "action_guard_denylist.json",
        "action_approvals.json",
        "approved_dirs.snapshot.json",
    }
)


def _home_dir(environ: Mapping[str, str]) -> Path:
    raw = str(environ.get("HOME") or environ.get("USERPROFILE") or "").strip()
    if raw:
        return Path(raw)
    return Path.home()


def default_user_data_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Same layout as the Electron shell's ``app.getPath('userData')``."""

    env = dict(os.environ if environ is None else environ)
    override = str(env.get(USER_DATA_DIR_ENV, "")).strip()
    if override:
        return Path(override)

    home = _home_dir(env)
    if os.name == "nt":
        app_data = str(env.get("APPDATA", "")).strip()
        base = Path(app_data) if app_data else home / "AppData" / "Roaming"
        return base / APP_NAME
    if sys_platform_is_darwin():
        return home / "Library" / "Application Support" / APP_NAME
    xdg = str(env.get("XDG_CONFIG_HOME", "")).strip()
    config_home = Path(xdg) if xdg else home / ".config"
    return config_home / APP_NAME


def sys_platform_is_darwin() -> bool:
    return sys.platform == "darwin"


def user_data_dir(environ: Mapping[str, str] | None = None) -> Path:
    return default_user_data_dir(environ)


def control_secret_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / _CONTROL_SECRET_BASENAME


def protection_pause_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "protection_pause.json"


def config_json_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "config.json"


def action_guard_policy_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "action_guard_policy.json"


def action_guard_denylist_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "action_guard_denylist.json"


def action_approvals_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "action_approvals.json"


def approved_dirs_snapshot_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "approved_dirs.snapshot.json"


def hook_state_dir(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "hook_state"


def instance_dir(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "instance"


def mcp_audit_log_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "logs" / "mcp_audit.log"


def mcp_session_log_path(environ: Mapping[str, str] | None = None) -> Path:
    return user_data_dir(environ) / "logs" / "mcp_session.log"


def validate_agent_visible_environ(environ: Mapping[str, str]) -> list[str]:
    """Return human-readable violations when agent-facing env leaks control locations."""

    violations: list[str] = []
    user_root = str(user_data_dir(environ).resolve())
    secret_path = str(control_secret_path(environ).resolve())

    for key, value in environ.items():
        if not key.startswith("AGENTSHIELD_"):
            continue
        if key in _CONTROL_PATH_ENV_VARS:
            violations.append(f"{key} must not appear in agent-visible environment")
            continue
        if key not in AGENT_VISIBLE_ENV_VARS:
            violations.append(f"{key} is not an allowed agent-visible AgentShield variable")

    for key, value in environ.items():
        text = str(value or "")
        if not text:
            continue
        lowered = text.lower()
        if user_root.lower() in lowered:
            violations.append(f"{key} reveals the AgentShield user data directory")
        if secret_path.lower() in lowered:
            violations.append(f"{key} reveals the control secret location")
        for basename in _CONTROL_BASENAMES:
            if basename in lowered and key.startswith("AGENTSHIELD_"):
                violations.append(f"{key} may reveal a protected control file name ({basename})")

    return violations


def env_contains_user_data_path(value: str, environ: Mapping[str, str] | None = None) -> bool:
    text = str(value or "")
    if not text:
        return False
    root = str(user_data_dir(environ).resolve()).lower()
    return root in text.lower()