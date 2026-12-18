import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Iterator

from app.database.calendar import SCHEMA
from app.database.results import RESULTS_SCHEMA


@contextmanager
def schedule_store(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
        db.execute(RESULTS_SCHEMA)
        db.execute("""
            CREATE TABLE IF NOT EXISTS sync_schedule (
                task TEXT PRIMARY KEY,
                due_at REAL NOT NULL,
                failures INTEGER NOT NULL
            )
        """)
        yield db


def is_due(db: sqlite3.Connection, task: str, now: datetime) -> bool:
    row = db.execute("SELECT due_at FROM sync_schedule WHERE task = ?", (task,)).fetchone()
    return row is None or row[0] <= now.timestamp()


def schedule(db: sqlite3.Connection, task: str, due: datetime, failures: int = 0) -> None:
    with db:
        db.execute(
            "INSERT OR REPLACE INTO sync_schedule VALUES (?, ?, ?)",
            (task, due.timestamp(), failures),
        )


def retry(db: sqlite3.Connection, task: str, now: datetime) -> datetime:
    row = db.execute("SELECT failures FROM sync_schedule WHERE task = ?", (task,)).fetchone()
    failures = row[0] if row else 0
    minutes = min(30 * 2 ** min(failures, 6), 1440)
    due = now + timedelta(minutes=minutes)
    schedule(db, task, due, failures + 1)
    return due


def pending_sessions(db: sqlite3.Connection, now: datetime) -> list[int]:
    cutoff = (now - timedelta(minutes=30)).astimezone(UTC).isoformat(timespec="microseconds")
    rows = db.execute(
        """SELECT s.session_key FROM sessions s
           JOIN meetings m USING (meeting_key)
           LEFT JOIN sync_schedule q ON q.task = 'results:' || s.session_key
           WHERE s.date_end <= ? AND s.is_cancelled IS NOT TRUE AND m.is_cancelled IS NOT TRUE
             AND (q.due_at IS NULL OR q.due_at <= ?)
             AND NOT EXISTS (
                 SELECT 1 FROM session_results r WHERE r.session_key = s.session_key
             )
           ORDER BY q.due_at IS NOT NULL, q.due_at, s.date_end DESC
           LIMIT 10""", (cutoff, now.timestamp())
    )
    return [row[0] for row in rows]
