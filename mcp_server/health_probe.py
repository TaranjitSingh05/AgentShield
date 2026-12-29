"""One-shot stdio MCP health check (official MCP client). Prints JSON to stdout."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters, get_default_environment

def _harmless_probe_text() -> str:
    sample = _project_root() / "mcp_server" / "sample_docs" / "harmless.txt"
    try:
        text = sample.read_text(encoding="utf-8").strip()
    except OSError:
        text = ""
    if text:
        return text
    return "Lorem ipsum dolor sit amet, consectetur adipiscing elit."
_EXPECTED_TOOLS = frozenset(
    {
        "secure_read_document",
        "scan_text",
        "scan_content",
        "secure_fetch_url",
        "list_approved_documents",
        "check_action",
    }
)


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _server_env() -> dict[str, str]:
    env = get_default_environment()
    for key, value in os.environ.items():
        if key.startswith("AGENTSHIELD_") or key in {"PYTHONPATH", "PYTHONUNBUFFERED", "PYTHONNOUSERSITE"}:
            env[key] = value
    root = _project_root()
    if "PYTHONPATH" not in env or not str(env.get("PYTHONPATH", "")).strip():
        env["PYTHONPATH"] = str(root)
    return env


def _json_from_blob(blob: str) -> dict:
    for candidate in (blob.strip(), *(line.strip() for line in blob.splitlines() if line.strip())):
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            if "decision" in parsed:
                return parsed
            inner = parsed.get("result")
            if isinstance(inner, dict):
                return inner
            if isinstance(inner, str):
                return _json_from_blob(inner)
            return parsed
    start = blob.find("{")
    end = blob.rfind("}")
    if start >= 0 and end > start:
        parsed = json.loads(blob[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("expected JSON object in scan_text result")


def _result_blob(result) -> str:
    parts: list[str] = []
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        parts.append(json.dumps(structured, ensure_ascii=False))
    for block in result.content or []:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


async def _async_probe() -> dict:
    root = _project_root()
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server"],
        env=_server_env(),
        cwd=str(root),
    )
    checks: dict[str, bool] = {
        "stdio_connect": False,
        "tools_listed": False,
        "self_test_scan": False,
    }
    tool_names: list[str] = []
    scan_decision = ""

    async with Client(params) as client:
        checks["stdio_connect"] = True
        listed = await client.list_tools()
        tool_names = sorted(tool.name for tool in listed.tools)
        checks["tools_listed"] = set(tool_names) == _EXPECTED_TOOLS

        probe_text = _harmless_probe_text()
        scan = await client.call_tool("scan_text", {"text": probe_text})
        blob = _result_blob(scan)
        if probe_text not in blob:
            payload = _json_from_blob(blob)
            scan_decision = str(payload.get("decision", "")).lower()
            checks["self_test_scan"] = scan_decision == "allow"

    ok = all(checks.values())
    return {
        "ok": ok,
        "checks": checks,
        "tools": tool_names,
        "scan_decision": scan_decision or "unknown",
    }


def main() -> int:
    try:
        result = asyncio.run(_async_probe())
    except Exception as exc:  # noqa: BLE001 — health probe reports failure as JSON
        payload = {
            "ok": False,
            "checks": {
                "stdio_connect": False,
                "tools_listed": False,
                "self_test_scan": False,
            },
            "error": type(exc).__name__,
        }
        print(json.dumps(payload, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())