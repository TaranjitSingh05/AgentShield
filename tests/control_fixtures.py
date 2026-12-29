from __future__ import annotations

import json
import time
from pathlib import Path

from control_integrity import build_signed_envelope, sign_response_entry

PAUSE_FILE_ENV = "AGENTSHIELD_PROTECTION_PAUSE_FILE"


def write_control_secret(tmp_path: Path, secret: bytes | None = None) -> bytes:
    value = secret if secret is not None else b"test-control-secret-value"
    path = tmp_path / "control_secret"
    path.write_text(json.dumps({"secret": value.decode("utf-8")}), encoding="utf-8")
    return value


def write_signed_pause(
    tmp_path: Path,
    *,
    secret: bytes,
    paused: bool,
    until_ms: int | None = None,
    started_ms: int | None = None,
) -> Path:
    path = tmp_path / "protection_pause.json"
    now = int(time.time() * 1000)
    payload: dict = {
        "paused": paused,
        "until": until_ms,
        "note": "test",
        "started_at_ms": started_ms if started_ms is not None else (now if paused else None),
        "updated_at": "2020-01-01T00:00:00Z",
    }
    envelope = build_signed_envelope(payload, secret)
    path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return path


def write_signed_policy(tmp_path: Path, secret: bytes, policy: dict) -> Path:
    path = tmp_path / "action_guard_policy.json"
    path.write_text(json.dumps(build_signed_envelope(policy, secret), indent=2), encoding="utf-8")
    return path


def write_signed_snapshot(tmp_path: Path, secret: bytes, approved: Path) -> Path:
    path = tmp_path / "approved_dirs.snapshot.json"
    body = {"approvedDirs": [str(approved)], "updated_at": "2020-01-01T00:00:00Z"}
    path.write_text(json.dumps(build_signed_envelope(body, secret), indent=2), encoding="utf-8")
    return path


def guard_env_base(tmp_path: Path, approved: Path, *, secret: bytes) -> dict[str, str]:
    write_control_secret(tmp_path, secret)
    snapshot = write_signed_snapshot(tmp_path, secret, approved)
    policy = write_signed_policy(
        tmp_path,
        secret,
        {
            "enabled": True,
            "approvalTimeoutSec": 30,
            "taintedOutbound": "require_approval",
            "taintedDestructive": "deny",
            "taintedOther": "require_approval",
        },
    )
    return {
        "AGENTSHIELD_APPROVED_DIRS": str(approved),
        "AGENTSHIELD_APPROVED_DIRS_SNAPSHOT": str(snapshot),
        "AGENTSHIELD_PROTECTION_PAUSE_FILE": str(tmp_path / "protection_pause.json"),
        "AGENTSHIELD_ACTION_GUARD_POLICY_FILE": str(policy),
        "AGENTSHIELD_ACTION_APPROVALS_FILE": str(tmp_path / "action_approvals.json"),
        "AGENTSHIELD_ACTION_DENYLIST_FILE": str(tmp_path / "action_guard_denylist.json"),
        "AGENTSHIELD_MCP_AUDIT_LOG": str(tmp_path / "audit.log"),
        "AGENTSHIELD_HOOK_STATE_DIR": str(tmp_path / "hook_state"),
        "AGENTSHIELD_USER_CONFIG_FILE": str(tmp_path / "config.json"),
        "AGENTSHIELD_INSTANCE_DIR": str(tmp_path / "instance"),
    }


def signed_approval_response(decision: str, secret: bytes) -> dict:
    entry = {
        "decision": decision,
        "always_deny": False,
        "resolved_at": "2020-01-01T00:00:00Z",
        "action_type": "run_command",
        "target": "echo",
    }
    return sign_response_entry(entry, secret)