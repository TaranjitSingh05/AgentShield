"""agentshield CLI entrypoint."""

from __future__ import annotations

import argparse
import json
import os
import sys

from agentshield_cli.action_gate import check_action_gate
from agentshield_cli.hook import run_hook_from_stdin, scan_file_cli, scan_text_cli
from agentshield_cli.session_store import load_session


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentshield",
        description=(
            "AgentShield local scanner and Claude Code hook helper. "
            "Detection is not guaranteed; failed scans fail closed."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan_p = sub.add_parser("scan", help="Scan a file under approved folders (same rules as MCP secure_read)")
    scan_p.add_argument("file", help="Path to the file")

    st_p = sub.add_parser("scan-text", help="Scan pasted text")
    st_p.add_argument("text", nargs="?", default="", help="Text to scan (or omit to read stdin)")

    ca_p = sub.add_parser(
        "check-action",
        help="Evaluate a sensitive action against session taint (non-blocking preview)",
    )
    ca_p.add_argument("--type", dest="action_type", required=True, help="Action type (see action guard docs)")
    ca_p.add_argument("--target", required=True, help="Action target (path, URL, command, …)")
    ca_p.add_argument("--session-id", default="cli", help="Session id for taint lookup")
    ca_p.add_argument("--summary", default="", help="Unused; reserved for desktop parity")

    sub.add_parser("hook", help="Claude Code hook mode (JSON on stdin, decision JSON on stdout)")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "hook":
        return run_hook_from_stdin()

    if args.command == "scan":
        result = scan_file_cli(args.file)
        sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
        return 0 if result.get("decision") == "allow" else 1

    if args.command == "scan-text":
        text = args.text
        if not text and not sys.stdin.isatty():
            text = sys.stdin.read()
        result = scan_text_cli(text)
        sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
        return 0 if result.get("safe_to_use") else 1

    if args.command == "check-action":
        session = load_session(args.session_id, environ=os.environ)
        gate = check_action_gate(
            args.action_type,
            args.target,
            tainted=session.tainted,
        )
        payload = {"decision": gate.decision, "reason": gate.reason, "tainted": session.tainted}
        sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
        if gate.decision == "allow":
            return 0
        if gate.decision == "ask":
            return 2
        return 1

    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())