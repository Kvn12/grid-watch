"""Cópia consistente do SQLite pela saída padrão e restauração pela entrada padrão."""

import argparse
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

from app.database.calendar import DEFAULT_DB
from app.scheduler.lock import worker_lock


def validate(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Falha na verificação de integridade")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Referências inválidas no banco")
    for table, columns in (
        ("seasons", "year"),
        ("meetings", "meeting_key, year, meeting_name, date_start, date_end"),
        ("sessions", "session_key, meeting_key, session_name, date_start, date_end"),
    ):
        db.execute(f"SELECT {columns} FROM {table} LIMIT 0")


def backup(path: Path, output: BinaryIO) -> None:
    with TemporaryDirectory() as folder:
        snapshot = Path(folder) / "snapshot.sqlite3"
        uri = path.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as source, closing(sqlite3.connect(snapshot)) as copy:
            source.backup(copy)
            validate(copy)
        with snapshot.open("rb") as stream:
            shutil.copyfileobj(stream, output)


def restore(path: Path, source: BinaryIO) -> None:
    with worker_lock(path), TemporaryDirectory() as folder:
        snapshot = Path(folder) / "snapshot.sqlite3"
        with snapshot.open("wb") as stream:
            shutil.copyfileobj(source, stream)
        with closing(sqlite3.connect(snapshot)) as copy:
            validate(copy)
            with closing(sqlite3.connect(path)) as target:
                copy.backup(target)


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup e recuperação do GridWatch")
    parser.add_argument("action", choices=["export", "restore"])
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    try:
        if args.action == "export":
            backup(args.db, sys.stdout.buffer)
        else:
            restore(args.db.resolve(), sys.stdin.buffer)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Falha na operação: {exc}\n")


if __name__ == "__main__":
    main()
