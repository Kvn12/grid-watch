from datetime import datetime
from pathlib import Path

from app.collectors.openf1 import OpenF1Client
from app.database.calendar import Record, read_meetings, save_season


async def sync_season(client: OpenF1Client, year: int, path: Path) -> None:
    meetings = await client.get_meetings(year)
    sessions = await client.get_sessions(year)
    save_season(path, year, meetings, sessions)


def grand_prix_calendar(path: Path, year: int | None = None) -> list[Record]:
    return [
        event for event in read_meetings(path, year)
        if "grand prix" in event["meeting_name"].casefold()
    ]


def find_event(
    path: Path, now: datetime, *, upcoming: bool, gp_only: bool = True
) -> Record | None:
    events = grand_prix_calendar(path) if gp_only else read_meetings(path)
    for event in events:
        if event["is_cancelled"]:
            continue
        start = datetime.fromisoformat(event["date_start"])
        end = datetime.fromisoformat(event["date_end"])
        if (upcoming and now < start) or (not upcoming and start <= now < end):
            return event
    return None
