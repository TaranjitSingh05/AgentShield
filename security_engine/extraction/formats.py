"""Supported upload/read suffixes and internal format keys (single source of truth)."""

from __future__ import annotations

FORMAT_SUFFIXES: dict[str, str] = {
    ".txt": "txt",
    ".text": "txt",
    ".pdf": "pdf",
    ".docx": "docx",
    ".html": "html",
    ".htm": "html",
    ".md": "md",
    ".markdown": "md",
    ".eml": "eml",
    ".xlsx": "xlsx",
    ".csv": "csv",
    ".pptx": "pptx",
    ".rtf": "rtf",
    ".json": "json",
}

ALLOWED_SUFFIXES = frozenset(FORMAT_SUFFIXES.keys())

__all__ = ["ALLOWED_SUFFIXES", "FORMAT_SUFFIXES"]