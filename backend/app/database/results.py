import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from app.database.calendar import Record, _reader
from app.schemas.results import SessionDriver

RESULTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS session_results (
    session_key INTEGER NOT NULL REFERENCES sessions(session_key),
    driver_number INTEGER NOT NULL,
    position INTEGER,
    raw_data TEXT NOT NULL,
    last_updated_at TEXT NOT NULL,
    PRIMARY KEY (session_key, driver_number)
)
"""


DRIVERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS session_drivers (
    session_key INTEGER NOT NULL,
    driver_number INTEGER NOT NULL,
    full_name TEXT,
    name_acronym TEXT,
    team_name TEXT,
    PRIMARY KEY (session_key, driver_number),
    FOREIGN KEY (session_key, driver_number)
        REFERENCES session_results(session_key, driver_number)
)
"""


def save_results(
    path: Path, key: int, results: list[Record], profiles: list[SessionDriver] | None = None
) -> None:
    if not results:
        return
    drivers = {row["driver_number"] for row in results}
    if len(drivers) != len(results):
        raise ValueError("Piloto duplicado na classificação")
    if not any(row["position"] == 1 for row in results):
        raise ValueError("Classificação sem primeiro colocado")

    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute(RESULTS_SCHEMA)
        session = db.execute(
            "SELECT meeting_key FROM sessions WHERE session_key = ?", (key,)
        ).fetchone()
        if not session or any(
            row["session_key"] != key or row["meeting_key"] != session[0] for row in results
        ):
            raise ValueError("Resultado incompatível com a sessão local")
        previous = db.execute(
            "SELECT driver_number, raw_data FROM session_results WHERE session_key = ?", (key,)
        )
        incoming = {row["driver_number"]: row for row in results}
        for driver, payload in previous:
            if driver not in incoming:
                raise ValueError("Classificação incompleta: faltam pilotos")
            old = json.loads(payload)
            if old.get("points") is not None and incoming[driver].get("points") is None:
                raise ValueError("Classificação incompleta: faltam pontos")
        updated = datetime.now(UTC).isoformat()
        db.executemany(
            """INSERT INTO session_results
               (session_key, driver_number, position, raw_data, last_updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(session_key, driver_number) DO UPDATE SET
                   position = excluded.position, raw_data = excluded.raw_data,
                   last_updated_at = excluded.last_updated_at""",
            [(key, r["driver_number"], r["position"], json.dumps(r), updated) for r in results],
        )
        db.execute(DRIVERS_SCHEMA)
        db.executemany(
            """INSERT INTO session_drivers
               (session_key, driver_number, full_name, name_acronym, team_name)
               VALUES (:session_key, :driver_number, :full_name, :name_acronym, :team_name)
               ON CONFLICT(session_key, driver_number) DO UPDATE SET
                   full_name = COALESCE(excluded.full_name, session_drivers.full_name),
                   name_acronym = COALESCE(excluded.name_acronym, session_drivers.name_acronym),
                   team_name = COALESCE(excluded.team_name, session_drivers.team_name)""",
            [d.model_dump() for d in (profiles or []) if d.driver_number in drivers],
        )


def read_results(path: Path, key: int) -> list[Record] | None:
    with _reader(path) as db:
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sessions WHERE session_key = ?", (key,)).fetchone():
            return None
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "session_results" not in tables:
            return []
        profiles = {}
        if "session_drivers" in tables:
            for row in db.execute(
                "SELECT * FROM session_drivers WHERE session_key = ?", (key,)
            ):
                profiles[row["driver_number"]] = dict(row)
        rows = db.execute(
            """SELECT driver_number, raw_data FROM session_results WHERE session_key = ?
               ORDER BY position IS NULL, position, driver_number""", (key,)
        )
        return [json.loads(payload) | profiles.get(number, {}) for number, payload in rows]
