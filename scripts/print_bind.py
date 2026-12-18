"""Print the API host and port. Never prints secrets."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import BIND_HOST, DEFAULT_PORT
from project_env import load_project_env


def main() -> int:
    load_project_env()
    port = os.environ.get("AGENTSHIELD_PORT", str(DEFAULT_PORT)).strip()
    if not port.isdigit():
        print("Port setting is not a number.", file=sys.stderr)
        return 2
    print(BIND_HOST)
    print(port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
