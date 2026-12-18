"""Report whether demo environment variables are set.

Prints ``set`` or ``missing`` for each name. Never prints a value.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import project_env


def main() -> int:
    project_env.load_project_env()
    missing_required = False
    for name in project_env.DEMO_ENV_VARS:
        status = project_env.presence(os.environ.get(name))
        print(f"{name}: {status}")
        if status == "missing" and name in project_env.REQUIRED_DEMO_VARS:
            missing_required = True
    return 1 if missing_required else 0


if __name__ == "__main__":
    raise SystemExit(main())
