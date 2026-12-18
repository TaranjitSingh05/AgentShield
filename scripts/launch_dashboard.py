"""Start the Vite dev server with the project environment already loaded.

This process never prints environment values.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_env import load_project_env


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: launch_dashboard.py HOST PORT", file=sys.stderr)
        return 2
    host, port = sys.argv[1], sys.argv[2]
    if not port.isdigit():
        print("Dashboard port must be a number.", file=sys.stderr)
        return 2
    load_project_env()
    npm = "npm.cmd" if os.name == "nt" else "npm"
    command = [npm, "run", "dev", "--", "--host", host, "--port", port, "--strictPort"]
    return subprocess.call(command, cwd=ROOT / "frontend")


if __name__ == "__main__":
    raise SystemExit(main())
