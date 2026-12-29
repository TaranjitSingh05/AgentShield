"""Zip open helpers with decompression-bomb limits for OOXML and similar packages."""

from __future__ import annotations

import io
import zipfile
from typing import BinaryIO

DEFAULT_MAX_ZIP_ENTRIES = 5_000
DEFAULT_MAX_COMPRESSION_RATIO = 80.0
DEFAULT_MAX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024


class ZipValidationError(ValueError):
    """Archive failed structural or bomb-limit checks."""


def zip_structural_refusal_reason(
    data: bytes,
    *,
    max_uncompressed: int = DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_entries: int = DEFAULT_MAX_ZIP_ENTRIES,
    max_ratio: float = DEFAULT_MAX_COMPRESSION_RATIO,
    archive_label: str = "archive",
) -> str | None:
    """Return a short refusal reason, or ``None`` if acceptable."""

    try:
        _validate_zip_bytes(
            data,
            max_uncompressed=max_uncompressed,
            max_entries=max_entries,
            max_ratio=max_ratio,
            archive_label=archive_label,
        )
    except ZipValidationError as exc:
        return str(exc)
    return None


def open_zip_bytes(
    data: bytes,
    *,
    max_uncompressed: int = DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_entries: int = DEFAULT_MAX_ZIP_ENTRIES,
    max_ratio: float = DEFAULT_MAX_COMPRESSION_RATIO,
    archive_label: str = "archive",
) -> zipfile.ZipFile:
    """Open a zip after bomb and path checks (caller must close)."""

    _validate_zip_bytes(
        data,
        max_uncompressed=max_uncompressed,
        max_entries=max_entries,
        max_ratio=max_ratio,
        archive_label=archive_label,
    )
    return zipfile.ZipFile(io.BytesIO(data))


def open_zip_file(
    fp: BinaryIO,
    *,
    max_uncompressed: int = DEFAULT_MAX_UNCOMPRESSED_BYTES,
    max_entries: int = DEFAULT_MAX_ZIP_ENTRIES,
    max_ratio: float = DEFAULT_MAX_COMPRESSION_RATIO,
    archive_label: str = "archive",
) -> zipfile.ZipFile:
    data = fp.read()
    return open_zip_bytes(
        data,
        max_uncompressed=max_uncompressed,
        max_entries=max_entries,
        max_ratio=max_ratio,
        archive_label=archive_label,
    )


def _validate_zip_bytes(
    data: bytes,
    *,
    max_uncompressed: int,
    max_entries: int,
    max_ratio: float,
    archive_label: str,
) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ZipValidationError(str(exc)) from exc

    with zf:
        entries = zf.infolist()
        if len(entries) > max_entries:
            raise ZipValidationError(f"{archive_label} has too many entries")

        total_uncompressed = 0
        for info in entries:
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or ".." in name.split("/"):
                raise ZipValidationError(f"{archive_label} path not permitted")
            size = int(info.file_size)
            if size > max_uncompressed:
                raise ZipValidationError(f"{archive_label} entry uncompressed size too large")
            total_uncompressed += size
            if total_uncompressed > max_uncompressed:
                raise ZipValidationError(f"{archive_label} uncompressed total too large")
            compressed = int(info.compress_size)
            if compressed > 0 and size / compressed > max_ratio:
                raise ZipValidationError(f"{archive_label} compression ratio not permitted")