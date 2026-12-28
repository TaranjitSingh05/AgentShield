from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from security_engine.folder_watch.fingerprint import FileFingerprint


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class WatchedFolder:
    id: str
    path: str
    enabled: bool
    created_at: str


@dataclass(frozen=True)
class QuarantineRecord:
    id: str
    created_at: str
    original_path: str
    filename: str
    stored_path: str
    reason: str
    scan_id: str | None
    restored_at: str | None
    restored_path: str | None


@dataclass(frozen=True)
class FlaggedRecord:
    id: str
    created_at: str
    path: str
    filename: str
    scan_id: str | None
    risk_score: float | None


class WatchStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS watched_folders (
                    id TEXT PRIMARY KEY,
                    path TEXT NOT NULL UNIQUE,
                    enabled INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS watch_fingerprints (
                    path TEXT PRIMARY KEY,
                    size INTEGER NOT NULL,
                    mtime_ns INTEGER NOT NULL,
                    last_scan_id TEXT,
                    last_decision TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS quarantine_items (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    original_path TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    stored_path TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    scan_id TEXT,
                    restored_at TEXT,
                    restored_path TEXT
                );
                CREATE TABLE IF NOT EXISTS flagged_items (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    path TEXT NOT NULL UNIQUE,
                    filename TEXT NOT NULL,
                    scan_id TEXT,
                    risk_score REAL
                );
                """
            )
            conn.commit()

    def add_folder(self, folder_path: str) -> WatchedFolder:
        record = WatchedFolder(
            id=str(uuid4()),
            path=folder_path,
            enabled=True,
            created_at=_now(),
        )
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, path, enabled, created_at FROM watched_folders WHERE path = ?",
                (folder_path,),
            ).fetchone()
            if existing:
                return WatchedFolder(
                    id=existing["id"],
                    path=existing["path"],
                    enabled=bool(existing["enabled"]),
                    created_at=existing["created_at"],
                )
            conn.execute(
                "INSERT INTO watched_folders (id, path, enabled, created_at) VALUES (?, ?, 1, ?)",
                (record.id, record.path, record.created_at),
            )
            conn.commit()
        return record

    def list_folders(self) -> list[WatchedFolder]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, path, enabled, created_at FROM watched_folders ORDER BY created_at"
            ).fetchall()
        return [
            WatchedFolder(
                id=row["id"],
                path=row["path"],
                enabled=bool(row["enabled"]),
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def get_folder(self, folder_id: str) -> WatchedFolder | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, path, enabled, created_at FROM watched_folders WHERE id = ?",
                (folder_id,),
            ).fetchone()
        if row is None:
            return None
        return WatchedFolder(
            id=row["id"],
            path=row["path"],
            enabled=bool(row["enabled"]),
            created_at=row["created_at"],
        )

    def delete_folder(self, folder_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM watched_folders WHERE id = ?", (folder_id,))
            conn.commit()
            return cursor.rowcount > 0

    def set_enabled(self, folder_id: str, enabled: bool) -> WatchedFolder | None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE watched_folders SET enabled = ? WHERE id = ?",
                (1 if enabled else 0, folder_id),
            )
            conn.commit()
        return self.get_folder(folder_id)

    def fingerprints(self) -> dict[str, FileFingerprint]:
        with self._connect() as conn:
            rows = conn.execute("SELECT path, size, mtime_ns FROM watch_fingerprints").fetchall()
        return {
            row["path"]: FileFingerprint(size=int(row["size"]), mtime_ns=int(row["mtime_ns"]))
            for row in rows
        }

    def save_fingerprint(
        self,
        path: str,
        fingerprint: FileFingerprint,
        *,
        scan_id: str | None,
        decision: str | None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO watch_fingerprints (path, size, mtime_ns, last_scan_id, last_decision, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET
                    size = excluded.size,
                    mtime_ns = excluded.mtime_ns,
                    last_scan_id = excluded.last_scan_id,
                    last_decision = excluded.last_decision,
                    updated_at = excluded.updated_at
                """,
                (path, fingerprint.size, fingerprint.mtime_ns, scan_id, decision, _now()),
            )
            conn.commit()

    def delete_fingerprint(self, path: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM watch_fingerprints WHERE path = ?", (path,))
            conn.commit()

    def upsert_flagged(
        self,
        *,
        path: str,
        filename: str,
        scan_id: str | None,
        risk_score: float | None,
    ) -> FlaggedRecord:
        with self._connect() as conn:
            row = conn.execute("SELECT id, created_at FROM flagged_items WHERE path = ?", (path,)).fetchone()
            if row:
                conn.execute(
                    """
                    UPDATE flagged_items
                    SET filename = ?, scan_id = ?, risk_score = ?
                    WHERE path = ?
                    """,
                    (filename, scan_id, risk_score, path),
                )
                conn.commit()
                return FlaggedRecord(
                    id=row["id"],
                    created_at=row["created_at"],
                    path=path,
                    filename=filename,
                    scan_id=scan_id,
                    risk_score=risk_score,
                )
            record = FlaggedRecord(
                id=str(uuid4()),
                created_at=_now(),
                path=path,
                filename=filename,
                scan_id=scan_id,
                risk_score=risk_score,
            )
            conn.execute(
                """
                INSERT INTO flagged_items (id, created_at, path, filename, scan_id, risk_score)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (record.id, record.created_at, record.path, record.filename, record.scan_id, record.risk_score),
            )
            conn.commit()
            return record

    def list_flagged(self) -> list[FlaggedRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, path, filename, scan_id, risk_score
                FROM flagged_items
                ORDER BY created_at DESC
                """
            ).fetchall()
        return [
            FlaggedRecord(
                id=row["id"],
                created_at=row["created_at"],
                path=row["path"],
                filename=row["filename"],
                scan_id=row["scan_id"],
                risk_score=row["risk_score"],
            )
            for row in rows
        ]

    def clear_flagged(self, path: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM flagged_items WHERE path = ?", (path,))
            conn.commit()

    def add_quarantine(
        self,
        *,
        item_id: str,
        original_path: str,
        filename: str,
        stored_path: str,
        reason: str,
        scan_id: str | None,
    ) -> QuarantineRecord:
        record = QuarantineRecord(
            id=item_id,
            created_at=_now(),
            original_path=original_path,
            filename=filename,
            stored_path=stored_path,
            reason=reason,
            scan_id=scan_id,
            restored_at=None,
            restored_path=None,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO quarantine_items (
                    id, created_at, original_path, filename, stored_path, reason, scan_id, restored_at, restored_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """,
                (
                    record.id,
                    record.created_at,
                    record.original_path,
                    record.filename,
                    record.stored_path,
                    record.reason,
                    record.scan_id,
                ),
            )
            conn.commit()
        return record

    def list_quarantine(self, *, include_restored: bool = False) -> list[QuarantineRecord]:
        sql = """
            SELECT id, created_at, original_path, filename, stored_path, reason, scan_id, restored_at, restored_path
            FROM quarantine_items
        """
        if not include_restored:
            sql += " WHERE restored_at IS NULL"
        sql += " ORDER BY created_at DESC"
        with self._connect() as conn:
            rows = conn.execute(sql).fetchall()
        return [_quarantine_from_row(row) for row in rows]

    def get_quarantine(self, item_id: str) -> QuarantineRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, created_at, original_path, filename, stored_path, reason, scan_id, restored_at, restored_path
                FROM quarantine_items WHERE id = ?
                """,
                (item_id,),
            ).fetchone()
        if row is None:
            return None
        return _quarantine_from_row(row)

    def mark_restored(self, item_id: str, restored_path: str) -> QuarantineRecord | None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE quarantine_items SET restored_at = ?, restored_path = ? WHERE id = ?",
                (_now(), restored_path, item_id),
            )
            conn.commit()
        return self.get_quarantine(item_id)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn


def folder_to_dict(record: WatchedFolder) -> dict[str, Any]:
    return {
        "id": record.id,
        "path": record.path,
        "enabled": record.enabled,
        "created_at": record.created_at,
    }


def flagged_to_dict(record: FlaggedRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "created_at": record.created_at,
        "path": record.path,
        "filename": record.filename,
        "scan_id": record.scan_id,
        "risk_score": record.risk_score,
    }


def quarantine_to_dict(record: QuarantineRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "created_at": record.created_at,
        "original_path": record.original_path,
        "filename": record.filename,
        "stored_path": record.stored_path,
        "reason": record.reason,
        "scan_id": record.scan_id,
        "restored_at": record.restored_at,
        "restored_path": record.restored_path,
    }


def _quarantine_from_row(row: sqlite3.Row) -> QuarantineRecord:
    return QuarantineRecord(
        id=row["id"],
        created_at=row["created_at"],
        original_path=row["original_path"],
        filename=row["filename"],
        stored_path=row["stored_path"],
        reason=row["reason"],
        scan_id=row["scan_id"],
        restored_at=row["restored_at"],
        restored_path=row["restored_path"],
    )
