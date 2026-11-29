"""SQLite-backed shared memory with a 24-hour working window."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
from uuid import uuid4


DEFAULT_DB = Path(os.getenv("SYNTRA_MEMORY_DB", "data/syntra_memory.sqlite3"))
RETENTION = timedelta(hours=24)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("Timestamps must be timezone-aware.")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _lines(summary: str) -> list[str]:
    return [line.strip() for line in summary.splitlines() if line.strip()]


def validate_summary(summary: str) -> str:
    cleaned = "\n".join(_lines(summary))
    count = len(_lines(cleaned))
    if count < 2 or count > 5:
        raise ValueError("Activity summaries must contain between 2 and 5 non-empty lines.")
    if len(cleaned) > 2000:
        raise ValueError("Activity summary must not exceed 2000 characters.")
    return cleaned


class SharedMemory:
    """One shared memory store for the CEO and all nine specialist roles."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS shared_notes (
                    id TEXT PRIMARY KEY,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    created_by TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS working_events (
                    id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_by TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS archived_events (
                    id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    archived_at TEXT NOT NULL,
                    created_by TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_working_expires
                    ON working_events(expires_at);
                CREATE INDEX IF NOT EXISTS idx_archive_created
                    ON archived_events(created_at);
            """)

    def add_shared_note(self, note: str, created_by: str = "human",
                        now: datetime | None = None) -> dict:
        cleaned = note.strip()
        if not cleaned or len(cleaned) > 2000:
            raise ValueError("Shared note must contain 1-2000 characters.")
        item = {
            "id": str(uuid4()), "note": cleaned,
            "created_at": _timestamp(now or utc_now()), "created_by": created_by,
        }
        with self._connect() as db:
            db.execute(
                "INSERT INTO shared_notes(id,note,created_at,created_by) VALUES(?,?,?,?)",
                (item["id"], item["note"], item["created_at"], item["created_by"]),
            )
        return item

    def add_event(self, category: str, summary: str, created_by: str = "system",
                  now: datetime | None = None) -> dict:
        cleaned = validate_summary(summary)
        created = now or utc_now()
        item = {
            "id": str(uuid4()), "category": category[:80],
            "summary": cleaned, "created_at": _timestamp(created),
            "expires_at": _timestamp(created + RETENTION), "created_by": created_by[:80],
        }
        with self._connect() as db:
            db.execute(
                """INSERT INTO working_events
                   (id,category,summary,created_at,expires_at,created_by)
                   VALUES(?,?,?,?,?,?)""",
                (item["id"], item["category"], item["summary"], item["created_at"],
                 item["expires_at"], item["created_by"]),
            )
        return item

    def record_activity(self, category: str, title: str, detail: str,
                        created_by: str = "system",
                        now: datetime | None = None) -> dict:
        # Every automatic activity is deliberately stored as a concise two-line summary.
        summary = f"{title.strip()[:180]}\n{detail.strip()[:300]}"
        return self.add_event(category, summary, created_by, now)

    def archive_expired(self, now: datetime | None = None) -> int:
        current = now or utc_now()
        current_text = _timestamp(current)
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM working_events WHERE expires_at <= ? ORDER BY created_at",
                (current_text,),
            ).fetchall()
            for row in rows:
                db.execute(
                    """INSERT OR IGNORE INTO archived_events
                       (id,category,summary,created_at,archived_at,created_by)
                       VALUES(?,?,?,?,?,?)""",
                    (row["id"], row["category"], row["summary"], row["created_at"],
                     current_text, row["created_by"]),
                )
                db.execute("DELETE FROM working_events WHERE id = ?", (row["id"],))
        return len(rows)

    def context_for(self, agent: str, now: datetime | None = None) -> dict:
        self.archive_expired(now)
        with self._connect() as db:
            notes = db.execute(
                "SELECT id,note,created_at,created_by FROM shared_notes ORDER BY created_at"
            ).fetchall()
            events = db.execute(
                """SELECT id,category,summary,created_at,expires_at,created_by
                   FROM working_events ORDER BY created_at DESC LIMIT 100"""
            ).fetchall()
        return {
            "agent": agent,
            "shared_notes": [dict(row) for row in notes],
            "recent_events": [dict(row) for row in events],
            "memory_scope": "shared_by_all_10_roles",
        }

    def list_archive(self, limit: int = 100) -> list[dict]:
        self.archive_expired()
        with self._connect() as db:
            rows = db.execute(
                """SELECT id,category,summary,created_at,archived_at,created_by
                   FROM archived_events ORDER BY created_at DESC LIMIT ?""",
                (max(1, min(limit, 500)),),
            ).fetchall()
        return [dict(row) for row in rows]

    def status(self, now: datetime | None = None) -> dict:
        self.archive_expired(now)
        with self._connect() as db:
            working = db.execute("SELECT COUNT(*) FROM working_events").fetchone()[0]
            archived = db.execute("SELECT COUNT(*) FROM archived_events").fetchone()[0]
            notes = db.execute("SELECT COUNT(*) FROM shared_notes").fetchone()[0]
        return {
            "shared_notes": notes,
            "working_events": working,
            "archived_events": archived,
            "retention_hours": 24,
            "summary_lines": "2-5",
            "roles_share_one_memory": True,
        }


    def prompt_context(self, max_chars: int = 700) -> str:
        """Build one compact read-only context shared with every specialist."""
        context = self.context_for("ceo")
        parts = []
        for note in context["shared_notes"][-5:]:
            parts.append(f"Shared note: {note['note']}")
        for event in context["recent_events"][:5]:
            compact = " | ".join(event["summary"].splitlines())
            parts.append(f"Recent {event['category']}: {compact}")
        result = "\n".join(parts)
        if len(result) > max_chars:
            result = result[:max_chars].rsplit(" ", 1)[0]
        return result
