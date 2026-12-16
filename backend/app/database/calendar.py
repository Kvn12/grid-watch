import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "gridwatch.sqlite3"
Record = dict[str, Any]

SCHEMA = """
CREATE TABLE IF NOT EXISTS seasons (
    year INTEGER PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS meetings (
    meeting_key INTEGER PRIMARY KEY,
    year INTEGER NOT NULL REFERENCES seasons(year),
    meeting_name TEXT NOT NULL,
    meeting_official_name TEXT,
    location TEXT,
    country_name TEXT,
    circuit_short_name TEXT,
    date_start TEXT NOT NULL,
    date_end TEXT NOT NULL,
    is_cancelled INTEGER CHECK (is_cancelled IN (0, 1)),
    last_updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session_key INTEGER PRIMARY KEY,
    meeting_key INTEGER NOT NULL REFERENCES meetings(meeting_key),
    session_name TEXT NOT NULL,
    session_type TEXT NOT NULL,
    date_start TEXT NOT NULL,
    date_end TEXT NOT NULL,
    is_cancelled INTEGER CHECK (is_cancelled IN (0, 1)),
    last_updated_at TEXT NOT NULL
);
"""

MEETING_UPSERT = """
INSERT INTO meetings (
    meeting_key, year, meeting_name, meeting_official_name, location,
    country_name, circuit_short_name, date_start, date_end, is_cancelled, last_updated_at
) VALUES (
    :meeting_key, :year, :meeting_name, :meeting_official_name, :location,
    :country_name, :circuit_short_name, :date_start, :date_end, :is_cancelled, :last_updated_at
)
ON CONFLICT(meeting_key) DO UPDATE SET
    meeting_name = excluded.meeting_name,
    meeting_official_name = COALESCE(excluded.meeting_official_name, meetings.meeting_official_name),
    location = COALESCE(excluded.location, meetings.location),
    country_name = COALESCE(excluded.country_name, meetings.country_name),
    circuit_short_name = COALESCE(excluded.circuit_short_name, meetings.circuit_short_name),
    date_start = excluded.date_start,
    date_end = excluded.date_end,
    is_cancelled = COALESCE(excluded.is_cancelled, meetings.is_cancelled),
    last_updated_at = excluded.last_updated_at
"""

SESSION_UPSERT = """
INSERT INTO sessions (
    session_key, meeting_key, session_name, session_type,
    date_start, date_end, is_cancelled, last_updated_at
) VALUES (
    :session_key, :meeting_key, :session_name, :session_type,
    :date_start, :date_end, :is_cancelled, :last_updated_at
)
ON CONFLICT(session_key) DO UPDATE SET
    meeting_key = excluded.meeting_key,
    session_name = excluded.session_name,
    session_type = excluded.session_type,
    date_start = excluded.date_start,
    date_end = excluded.date_end,
    is_cancelled = COALESCE(excluded.is_cancelled, sessions.is_cancelled),
    last_updated_at = excluded.last_updated_at
"""


def _row(record: Record, updated: str) -> Record:
    row: Record = dict.fromkeys(
        ("meeting_official_name", "location", "country_name", "circuit_short_name", "is_cancelled")
    )
    row.update(record)
    for field in ("date_start", "date_end"):
        timestamp = datetime.fromisoformat(record[field])
        if timestamp.tzinfo is None:
            raise ValueError(f"Data sem fuso em {field}")
        row[field] = timestamp.astimezone(UTC).isoformat(timespec="microseconds")
    row["last_updated_at"] = updated
    return row


def save_season(path: Path, year: int, meetings: list[Record], sessions: list[Record]) -> None:
    if any(item["year"] != year for item in meetings + sessions):
        raise ValueError("Temporada inconsistente")
    path.parent.mkdir(parents=True, exist_ok=True)
    updated = datetime.now(UTC).isoformat()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)
        if not meetings and not sessions:
            return
        db.execute("INSERT INTO seasons VALUES (?) ON CONFLICT DO NOTHING", (year,))
        existing = dict(db.execute("SELECT meeting_key, year FROM meetings"))
        if any(existing.get(m["meeting_key"], year) != year for m in meetings + sessions):
            raise ValueError("Evento vinculado a outra temporada")
        owners = dict(db.execute(
            "SELECT session_key, year FROM sessions JOIN meetings USING (meeting_key)"
        ))
        if any(owners.get(s["session_key"], year) != year for s in sessions):
            raise ValueError("Sessão vinculada a outra temporada")
        db.executemany(MEETING_UPSERT, (_row(item, updated) for item in meetings))
        db.executemany(SESSION_UPSERT, (_row(item, updated) for item in sessions))


@contextmanager
def _reader(path: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        yield db


def read_season(path: Path, year: int) -> tuple[list[Record], list[Record]]:
    """Lê o calendário local sem criar ou modificar o arquivo."""
    with _reader(path) as db:
        db.execute("BEGIN")
        meetings = db.execute(
            "SELECT * FROM meetings WHERE year = ? ORDER BY date_start", (year,)
        )
        sessions = db.execute(
            """SELECT s.* FROM sessions s JOIN meetings m USING (meeting_key)
               WHERE m.year = ? ORDER BY s.date_start""", (year,)
        )
        return [dict(row) for row in meetings], [dict(row) for row in sessions]


def read_meetings(path: Path, year: int | None = None) -> list[Record]:
    with _reader(path) as db:
        rows = db.execute(
            """SELECT * FROM meetings WHERE (? IS NULL OR year = ?)
               ORDER BY date_start, meeting_key""", (year, year)
        )
        return [dict(row) for row in rows]


def read_meeting(path: Path, key: int) -> Record | None:
    with _reader(path) as db:
        row = db.execute("SELECT * FROM meetings WHERE meeting_key = ?", (key,)).fetchone()
        return dict(row) if row else None


def read_sessions(path: Path, key: int) -> list[Record] | None:
    with _reader(path) as db:
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM meetings WHERE meeting_key = ?", (key,)).fetchone():
            return None
        rows = db.execute(
            "SELECT * FROM sessions WHERE meeting_key = ? ORDER BY date_start, session_key",
            (key,),
        )
        return [dict(row) for row in rows]


def read_session(path: Path, key: int) -> Record | None:
    with _reader(path) as db:
        row = db.execute("SELECT * FROM sessions WHERE session_key = ?", (key,)).fetchone()
        return dict(row) if row else None
