from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

VALID_KINDS = frozenset({"scan", "quarantine", "flagged"})
VALID_ACTIONS = frozenset({"reviewed", "dismissed"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def review_key(kind: str, item_id: str) -> str:
    return f"{kind}:{item_id}"


class ReviewStore:
    """Persists that a person looked at an item. Does not change scan decisions."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS attention_reviews (
                    review_key TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reviewed_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def mark(self, *, kind: str, item_id: str, action: str) -> dict[str, Any]:
        if kind not in VALID_KINDS:
            raise ValueError("invalid_kind")
        if action not in VALID_ACTIONS:
            raise ValueError("invalid_action")
        if not item_id:
            raise ValueError("invalid_id")
        stamped = _now()
        key = review_key(kind, item_id)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO attention_reviews (review_key, kind, item_id, action, reviewed_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(review_key) DO UPDATE SET
                    action = excluded.action,
                    reviewed_at = excluded.reviewed_at
                """,
                (key, kind, item_id, action, stamped),
            )
            conn.commit()
        return {
            "key": key,
            "kind": kind,
            "id": item_id,
            "action": action,
            "reviewed_at": stamped,
        }

    def mark_many(self, targets: Iterable[tuple[str, str]], *, action: str) -> list[dict[str, Any]]:
        return [self.mark(kind=kind, item_id=item_id, action=action) for kind, item_id in targets]

    def reviewed_keys(self) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT review_key FROM attention_reviews").fetchall()
        return {row["review_key"] for row in rows}

    def is_reviewed(self, kind: str, item_id: str) -> bool:
        return review_key(kind, item_id) in self.reviewed_keys()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path)
        conn.row_factory = sqlite3.Row
        return conn
