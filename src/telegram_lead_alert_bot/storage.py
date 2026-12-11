"""SQLite storage for leads, with duplicate detection.

A lead is a duplicate when the same normalised contact sends the same
normalised message again (see :func:`models.message_hash`). The hash has a
UNIQUE constraint, so dedupe holds even if two intakes race.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .models import Lead

_SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    contact TEXT NOT NULL,
    category TEXT NOT NULL,
    message TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'telegram',
    priority TEXT NOT NULL DEFAULT 'NORMAL',
    priority_score INTEGER NOT NULL DEFAULT 0,
    dedupe_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads (created_at);
CREATE INDEX IF NOT EXISTS idx_leads_category ON leads (category);
"""


class DuplicateLeadError(Exception):
    """Raised when a lead with the same contact+message already exists."""


class LeadStore:
    """Thin SQLite wrapper. ``path`` may be ``:memory:`` for tests/demo."""

    def __init__(self, path: str | Path = "leads.db") -> None:
        self.path = str(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "LeadStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def exists(self, dedupe_hash: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM leads WHERE dedupe_hash = ?", (dedupe_hash,)
        ).fetchone()
        return row is not None

    def add(self, lead: Lead) -> Lead:
        """Insert a lead, returning it with its database ``id``.

        Raises :class:`DuplicateLeadError` if the same contact already sent
        the same message.
        """
        try:
            cursor = self._conn.execute(
                """
                INSERT INTO leads
                    (name, contact, category, message, source, priority,
                     priority_score, dedupe_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lead.name,
                    lead.contact,
                    lead.category,
                    lead.message,
                    lead.source,
                    lead.priority,
                    lead.priority_score,
                    lead.dedupe_hash,
                    lead.created_at.astimezone(timezone.utc).isoformat(),
                ),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DuplicateLeadError(
                "duplicate enquiry (already logged)"
            ) from exc
        return replace(lead, id=int(cursor.lastrowid))

    def all_leads(self) -> list[Lead]:
        rows = self._conn.execute(
            "SELECT * FROM leads ORDER BY created_at, id"
        ).fetchall()
        return [self._row_to_lead(row) for row in rows]

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM leads").fetchone()
        return int(row["n"])

    def counts_by_category(self, since: datetime | None = None) -> dict[str, int]:
        sql = "SELECT category, COUNT(*) AS n FROM leads"
        params: tuple[str, ...] = ()
        if since is not None:
            sql += " WHERE created_at >= ?"
            params = (since.astimezone(timezone.utc).isoformat(),)
        sql += " GROUP BY category ORDER BY category"
        return {
            row["category"]: int(row["n"])
            for row in self._conn.execute(sql, params).fetchall()
        }

    def counts_by_priority(self, since: datetime | None = None) -> dict[str, int]:
        sql = "SELECT priority, COUNT(*) AS n FROM leads"
        params: tuple[str, ...] = ()
        if since is not None:
            sql += " WHERE created_at >= ?"
            params = (since.astimezone(timezone.utc).isoformat(),)
        sql += " GROUP BY priority ORDER BY priority"
        return {
            row["priority"]: int(row["n"])
            for row in self._conn.execute(sql, params).fetchall()
        }

    @staticmethod
    def _row_to_lead(row: sqlite3.Row) -> Lead:
        return Lead(
            id=int(row["id"]),
            name=row["name"],
            contact=row["contact"],
            category=row["category"],
            message=row["message"],
            source=row["source"],
            priority=row["priority"],
            priority_score=int(row["priority_score"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
