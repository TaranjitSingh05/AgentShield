#!/usr/bin/env python
"""Wrapper so `python agentshield.py --help` works from the repo root."""

from agentshield_cli.main import main

if __name__ == "__main__":
    raise SystemExit(main())