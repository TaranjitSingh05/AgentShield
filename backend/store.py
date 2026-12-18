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

    def summary_rows(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, source_type, filename, payload_json
                FROM scan_results
                ORDER BY created_at DESC
                """
            ).fetchall()
        summaries: list[dict[str, Any]] = []
        for row in rows:
            summaries.append(
                _summary_from_row(
                    row_id=row["id"],
                    created_at=row["created_at"],
                    source_type=row["source_type"],
                    filename=row["filename"],
                    payload_json=row["payload_json"],
                )
            )
        return summaries

    def query_summaries(
        self,
        *,
        decision: str | None = None,
        status: str | None = None,
        source_type: str | None = None,
        strategy: str | None = None,
        q: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        needle = (q or "").strip().lower()
        matched: list[dict[str, Any]] = []
        for row in self.summary_rows():
            if decision is not None and row["decision"] != decision:
                continue
            if status is not None and row["status"] != status:
                continue
            if source_type is not None and row["source_type"] != source_type:
                continue
            if strategy is not None and row["strategy"] != strategy:
                continue
            if needle:
                haystack = f"{row['id']} {row['filename'] or ''}".lower()
                if needle not in haystack:
                    continue
            matched.append(row)
        return matched[offset : offset + limit], len(matched)

    def decision_counts(self) -> dict[str, int]:
        counts = {"scans": 0, "allowed": 0, "flagged": 0, "blocked": 0, "failed": 0}
        for row in self.summary_rows():
            counts["scans"] += 1
            if row["decision"] == "allow":
                counts["allowed"] += 1
            elif row["decision"] == "flag":
                counts["flagged"] += 1
            elif row["decision"] == "block":
                counts["blocked"] += 1
            if row["status"] == "failed":
                counts["failed"] += 1
        return counts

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


def _summary_from_row(
    *,
    row_id: str,
    created_at: str,
    source_type: str,
    filename: str | None,
    payload_json: str,
) -> dict[str, Any]:
    decision = None
    risk_score = None
    status = "failed"
    strategy = None
    error = "Stored scan payload could not be read."
    try:
        payload = json.loads(payload_json)
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict):
        decision = payload.get("decision") if isinstance(payload.get("decision"), str) else None
        status = payload.get("status") if isinstance(payload.get("status"), str) else "failed"
        strategy = payload.get("strategy") if isinstance(payload.get("strategy"), str) else None
        error = payload.get("error") if isinstance(payload.get("error"), str) else None
        risk = payload.get("risk_score")
        risk_score = risk if isinstance(risk, (int, float)) and not isinstance(risk, bool) else None
    return {
        "id": row_id,
        "created_at": created_at,
        "source_type": source_type,
        "filename": filename,
        "decision": decision,
        "risk_score": risk_score,
        "status": status,
        "strategy": strategy,
        "error": error,
    }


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
