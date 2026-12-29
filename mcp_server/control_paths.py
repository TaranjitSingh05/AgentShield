"""Paths the MCP guard must never read or list (AgentShield control and logs)."""

from __future__ import annotations

import os
from pathlib import Path

from mcp_server.action_policy_io import DENYLIST_FILE_ENV, POLICY_FILE_ENV
from mcp_server.approvals_io import APPROVALS_FILE_ENV
from mcp_server.audit import AUDIT_LOG_ENV
from mcp_server.session_log import SESSION_LOG_ENV
from protection_pause import PAUSE_FILE_ENV

HOOK_STATE_DIR_ENV = "AGENTSHIELD_HOOK_STATE_DIR"

_CONTROL_BASENAMES = frozenset(
    {
        "control_secret",
        "credentials.json",
        "protection_pause.json",
        "config.json",
        "action_guard_policy.json",
        "action_guard_denylist.json",
        "action_approvals.json",
        "approved_dirs.snapshot.json",
    }
)


def _env_path(env: dict[str, str], key: str) -> Path | None:
    raw = str(env.get(key, "")).strip()
    if not raw:
        return None
    return Path(raw)


def user_data_root(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = dict(os.environ if environ is None else environ)
    pause = _env_path(env, PAUSE_FILE_ENV)
    if pause is not None:
        return pause.parent
    instance = _env_path(env, "AGENTSHIELD_INSTANCE_DIR")
    if instance is not None:
        return instance.parent
    return None


def protected_directory_roots(environ: dict[str, str] | os._Environ[str] | None = None) -> list[Path]:
    env = dict(os.environ if environ is None else environ)
    roots: list[Path] = []
    root = user_data_root(env)
    if root is not None:
        roots.append(root)
    hook = _env_path(env, HOOK_STATE_DIR_ENV)
    if hook is not None:
        roots.append(hook)
    instance = _env_path(env, "AGENTSHIELD_INSTANCE_DIR")
    if instance is not None:
        roots.append(instance)
    return roots


def _path_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve(strict=False).relative_to(parent.resolve(strict=False))
        return True
    except (OSError, ValueError):
        return False


def is_protected_control_path(path: str | Path, *, environ: dict[str, str] | os._Environ[str] | None = None) -> bool:
    """True when ``path`` names an AgentShield control or audit file."""

    try:
        resolved = Path(path).resolve(strict=False)
    except OSError:
        resolved = Path(str(path))

    name = resolved.name.lower()
    if name in _CONTROL_BASENAMES:
        return True

    for root in protected_directory_roots(environ):
        if _path_within(resolved, root) or resolved == root:
            return True

    protected_files = (
        PAUSE_FILE_ENV,
        POLICY_FILE_ENV,
        DENYLIST_FILE_ENV,
        APPROVALS_FILE_ENV,
        AUDIT_LOG_ENV,
        SESSION_LOG_ENV,
        "AGENTSHIELD_USER_CONFIG_FILE",
        "AGENTSHIELD_APPROVED_DIRS_SNAPSHOT",
        "AGENTSHIELD_CONTROL_SECRET_FILE",
    )
    env = dict(os.environ if environ is None else environ)
    for key in protected_files:
        entry = _env_path(env, key)
        if entry is not None and resolved == entry.resolve(strict=False):
            return True

    if name.endswith(".log"):
        for root in protected_directory_roots(environ):
            if _path_within(resolved, root):
                return True

    return False