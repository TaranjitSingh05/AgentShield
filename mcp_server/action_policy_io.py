"""Load action guard policy and deny rules from disk."""

from __future__ import annotations

import json
import os
from pathlib import Path

from control_integrity import read_signed_envelope
from security_engine.action_guard import ActionGuardPolicy, default_policy, load_policy_from_mapping

POLICY_FILE_ENV = "AGENTSHIELD_ACTION_GUARD_POLICY_FILE"
DENYLIST_FILE_ENV = "AGENTSHIELD_ACTION_DENYLIST_FILE"


def policy_file_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(POLICY_FILE_ENV)
    if raw is not None and str(raw).strip():
        return Path(str(raw).strip())
    from agentshield_paths import action_guard_policy_path

    return action_guard_policy_path(env)


def denylist_file_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(DENYLIST_FILE_ENV)
    if raw is not None and str(raw).strip():
        return Path(str(raw).strip())
    from agentshield_paths import action_guard_denylist_path

    return action_guard_denylist_path(env)


def load_action_policy(environ: dict[str, str] | os._Environ[str] | None = None) -> ActionGuardPolicy:
    path = policy_file_path(environ)
    if path is None or not path.is_file():
        return default_policy()
    payload, _err = read_signed_envelope(path, environ=environ)
    if payload is None:
        return default_policy()
    return load_policy_from_mapping(payload)


def load_deny_rules(environ: dict[str, str] | os._Environ[str] | None = None) -> list[tuple[str, str]]:
    path = denylist_file_path(environ)
    if path is None or not path.is_file():
        return []
    payload, _err = read_signed_envelope(path, environ=environ)
    if payload is None:
        return []
    entries = payload.get("rules")
    if not isinstance(entries, list):
        return []
    rules: list[tuple[str, str]] = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        action_type = str(item.get("action_type") or item.get("actionType") or "").strip().lower()
        target = _normalize_target(str(item.get("target") or ""))
        if action_type and target:
            rules.append((action_type, target))
    return rules


def save_deny_rules(path: Path, rules: list[tuple[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "rules": [{"action_type": a, "target": t} for a, t in rules],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def is_always_denied(action_type: str, target: str, rules: list[tuple[str, str]]) -> bool:
    normalized_type = str(action_type or "").strip().lower()
    normalized_target = _normalize_target(target)
    for rule_type, rule_target in rules:
        if rule_type == normalized_type and rule_target == normalized_target:
            return True
    return False


def _normalize_target(raw: str) -> str:
    return str(raw or "").strip().lower()[:512]