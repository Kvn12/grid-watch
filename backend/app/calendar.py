import argparse
import asyncio
import sqlite3
from pathlib import Path

import httpx

from app.collectors.openf1 import OpenF1Client, OpenF1Error
from app.database.calendar import DEFAULT_DB, read_season
from app.services.calendar import sync_season


async def sync(year: int, path: Path) -> None:
    async with httpx.AsyncClient() as http:
        await sync_season(OpenF1Client(http), year, path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Calendário local do GridWatch")
    parser.add_argument("action", choices=["sync", "show"])
    parser.add_argument("year", type=int)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    try:
        if args.action == "sync":
            asyncio.run(sync(args.year, args.db))
        meetings, sessions = read_season(args.db, args.year)
    except (OpenF1Error, sqlite3.Error, OSError, ValueError) as exc:
        parser.exit(1, f"Falha ao acessar o calendário: {exc}\n")

    print(f"{args.year}: {len(meetings)} eventos e {len(sessions)} sessões locais")
    if args.action == "show":
        for meeting in meetings:
            print(meeting["meeting_name"], meeting["date_start"])
            for session in sessions:
                if session["meeting_key"] == meeting["meeting_key"]:
                    print("  ", session["session_name"], session["date_start"])


if __name__ == "__main__":
    main()
