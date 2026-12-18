from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class StoredScan:
    id: str
    created_at: str
    source_type: str
    filename: str | None
    payload: dict[str, Any]


class ScanStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_results (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    filename TEXT,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def insert(
        self,
        *,
        source_type: str,
        filename: str | None,
        payload: dict[str, Any],
    ) -> StoredScan:
        record = StoredScan(
            id=str(uuid4()),
            created_at=datetime.now(timezone.utc).isoformat(),
            source_type=source_type,
            filename=filename,
            payload=payload,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scan_results (id, created_at, source_type, filename, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.created_at,
                    record.source_type,
                    record.filename,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )
            conn.commit()
        return record

    def get(self, scan_id: str) -> StoredScan | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, created_at, source_type, filename, payload_json FROM scan_results WHERE id = ?",
                (scan_id,),
            ).fetchone()
        if row is None:
            return None
        return StoredScan(
            id=row["id"],
            created_at=row["created_at"],
            source_type=row["source_type"],
            filename=row["filename"],
            payload=json.loads(row["payload_json"]),
        )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn


def stored_to_response(record: StoredScan) -> dict[str, Any]:
    body = dict(record.payload)
    body.update(
        {
            "id": record.id,
            "created_at": record.created_at,
            "source_type": record.source_type,
            "filename": record.filename,
        }
    )
    return body
