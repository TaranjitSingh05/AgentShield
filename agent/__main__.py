"""Start the demo summariser. Keys are read from the environment after .env is loaded."""

from __future__ import annotations

import sys

from agent.summarizer import SummarizerAgent
from project_env import load_project_env, require_demo_environment


def main(argv: list[str] | None = None) -> int:
    load_project_env()
    try:
        require_demo_environment()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print(
            "Usage: python -m agent <path-inside-approved-folder>",
            file=sys.stderr,
        )
        return 2

    print(SummarizerAgent.from_env().summarize(args[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
