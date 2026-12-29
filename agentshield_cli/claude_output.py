"""JSON responses for Claude Code hooks."""

from __future__ import annotations

import json
from typing import Any


def pre_tool_allow() -> str:
    return "{}\n"


def pre_tool_deny(reason: str) -> str:
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason[:4000],
        }
    }
    return json.dumps(payload, ensure_ascii=False) + "\n"


def pre_tool_ask(reason: str) -> str:
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason[:4000],
        }
    }
    return json.dumps(payload, ensure_ascii=False) + "\n"


def post_tool_additional_context(message: str) -> str:
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": message[:10000],
        }
    }
    return json.dumps(payload, ensure_ascii=False) + "\n"


def post_tool_allow() -> str:
    return "{}\n"


def print_stdout(text: str) -> None:
    import sys

    sys.stdout.write(text)
    sys.stdout.flush()