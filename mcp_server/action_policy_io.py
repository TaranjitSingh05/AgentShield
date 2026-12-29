"""Load action guard policy and deny rules from disk."""

from __future__ import annotations

import json
import os
from pathlib import Path

from security_engine.action_guard import ActionGuardPolicy, default_policy, load_policy_from_mapping

POLICY_FILE_ENV = "AGENTSHIELD_ACTION_GUARD_POLICY_FILE"
DENYLIST_FILE_ENV = "AGENTSHIELD_ACTION_DENYLIST_FILE"


def policy_file_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(POLICY_FILE_ENV)
    if raw is None or not str(raw).strip():
        return None
    return Path(str(raw).strip())


def denylist_file_path(environ: dict[str, str] | os._Environ[str] | None = None) -> Path | None:
    env = os.environ if environ is None else environ
    raw = env.get(DENYLIST_FILE_ENV)
    if raw is None or not str(raw).strip():
        return None
    return Path(str(raw).strip())


def load_action_policy(environ: dict[str, str] | os._Environ[str] | None = None) -> ActionGuardPolicy:
    path = policy_file_path(environ)
    if path is None or not path.is_file():
        return default_policy()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default_policy()
    if not isinstance(raw, dict):
        return default_policy()
    return load_policy_from_mapping(raw)


def load_deny_rules(environ: dict[str, str] | os._Environ[str] | None = None) -> list[tuple[str, str]]:
    path = denylist_file_path(environ)
    if path is None or not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    entries = raw.get("rules") if isinstance(raw, dict) else raw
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