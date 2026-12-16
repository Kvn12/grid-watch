import sqlite3
from contextlib import closing

import httpx
import pytest

from app.collectors.openf1 import OpenF1Client, OpenF1Error
from app.database.calendar import read_season, save_season
from app.services.calendar import sync_season

COMMON = {
    "year": 2026,
    "meeting_key": 1304,
    "date_start": "2026-02-11T10:00:00+03:00",
    "date_end": "2026-02-11T19:00:00+03:00",
    "is_cancelled": False,
}
MEETING = dict(COMMON, meeting_name="Pre-Season Testing", country_name="Bahrain")
SESSION = dict(COMMON, session_key=11465, session_name="Day 1", session_type="Practice")


@pytest.mark.anyio
async def test_repeat_sync_and_offline_read(tmp_path):
    path = tmp_path / "data" / "calendar.sqlite3"
    data = {"meetings": [MEETING], "sessions": [SESSION]}

    def respond(request):
        return httpx.Response(200, json=data[request.url.path.split("/")[-1]])

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        client = OpenF1Client(http)
        await sync_season(client, 2026, path)
        await sync_season(client, 2026, path)

    meetings, sessions = read_season(path, 2026)
    assert len(meetings) == len(sessions) == 1
    assert meetings[0]["meeting_key"] == sessions[0]["meeting_key"]
    assert sessions[0]["date_start"] == "2026-02-11T07:00:00.000000+00:00"
    assert meetings[0]["last_updated_at"].endswith("+00:00")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT year FROM seasons").fetchall() == [(2026,)]


def test_updates_preserve_missing_fields_and_history(tmp_path):
    path = tmp_path / "calendar.db"
    save_season(path, 2026, [MEETING], [SESSION, dict(SESSION, session_key=11466)])
    changed = dict(COMMON, meeting_name="Testing", is_cancelled=True)
    save_season(path, 2026, [changed], [dict(SESSION, is_cancelled=True)])
    save_season(path, 2026, [], [])
    meetings, sessions = read_season(path, 2026)
    assert len(meetings) == 1
    assert meetings[0]["meeting_name"] == "Testing"
    assert meetings[0]["country_name"] == "Bahrain"
    assert meetings[0]["is_cancelled"]
    assert {s["session_key"]: s["is_cancelled"] for s in sessions} == {11465: 1, 11466: 0}


def test_rollback_on_orphan_session(tmp_path):
    path = tmp_path / "calendar.db"
    save_season(path, 2026, [MEETING], [SESSION])
    before = read_season(path, 2026)
    with pytest.raises(sqlite3.IntegrityError):
        save_season(path, 2026, [dict(MEETING, location="New")], [dict(SESSION, meeting_key=0)])
    assert read_season(path, 2026) == before


def test_seasons_are_isolated(tmp_path):
    path = tmp_path / "calendar.db"
    save_season(path, 2026, [MEETING], [SESSION])
    other = dict(MEETING, year=2025, meeting_key=1)
    save_season(path, 2025, [other], [])
    assert read_season(path, 2025)[1] == []
    with pytest.raises(ValueError):
        save_season(path, 2025, [other], [dict(SESSION, year=2025, meeting_key=1)])
    assert len(read_season(path, 2026)[1]) == 1


@pytest.mark.anyio
async def test_failed_fetch_does_not_write(tmp_path):
    path = tmp_path / "calendar.db"

    def respond(request):
        if request.url.path.endswith("/sessions"):
            return httpx.Response(503)
        return httpx.Response(200, json=[MEETING])

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        with pytest.raises(OpenF1Error):
            await sync_season(OpenF1Client(http), 2026, path)
    assert not path.exists()


def test_offline_read_never_creates_database(tmp_path):
    path = tmp_path / "absent.db"
    with pytest.raises(sqlite3.OperationalError):
        read_season(path, 2026)
    assert not path.exists()
