from pathlib import Path

from app.collectors.openf1 import OpenF1Client
from app.database.calendar import save_season


async def sync_season(client: OpenF1Client, year: int, path: Path) -> None:
    meetings = await client.get_meetings(year)
    sessions = await client.get_sessions(year)
    save_season(path, year, meetings, sessions)
