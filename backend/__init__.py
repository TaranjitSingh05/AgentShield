"""Flask REST API that orchestrates security_engine scans (no detection logic)."""

from backend.app import create_app

__all__ = ["create_app"]
