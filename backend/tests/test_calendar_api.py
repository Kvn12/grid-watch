from datetime import datetime

import httpx
import pytest

from app.api.routes import calendar
from app.database.calendar import save_season
from app.main import app

pytestmark = pytest.mark.anyio


def event(key, day, year=2026, **changes):
    return {
        "year": year,
        "meeting_key": key,
        "meeting_name": f"Grand Prix {key}",
        "date_start": f"{year}-01-{day:02}T01:00:00+00:00",
        "date_end": f"{year}-01-{day + 2:02}T18:00:00+00:00",
        "is_cancelled": False,
        **changes,
    }


@pytest.fixture
async def client(tmp_path, monkeypatch):
    path = tmp_path / "calendar.db"
    monkeypatch.setattr(calendar, "DEFAULT_DB", path)
    meetings = [
        event(4, 20), event(3, 12, is_cancelled=True),
        event(2, 8, meeting_name="Pre-Season Testing"), event(1, 5),
    ]
    practice = dict(event(1, 5), session_key=10, session_name="Practice 1",
                    session_type="Practice", date_end="2026-01-05T02:00:00Z")
    sprint = dict(event(1, 6), session_key=11, session_name="Sprint",
                  session_type="Race", is_cancelled=True)
    save_season(path, 2026, meetings, [sprint, practice])
    save_season(path, 2027, [event(5, 5, 2027)], [])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
    ) as http:
        yield http


async def test_calendar(client):
    result = await client.get("calendar/2026")
    assert result.status_code == 200
    entries = result.json()
    assert [item["meeting_key"] for item in entries] == [1, 3, 4]
    assert entries[1]["is_cancelled"] is True
    assert entries[0]["date_start"] == "2026-01-04T22:00:00-03:00"
    assert entries[0]["last_updated_at"].endswith("-03:00")
    assert (await client.get("meetings/1")).json() == entries[0]
    assert (await client.get("calendar/2030")).json() == []


@pytest.mark.parametrize("instant,current,upcoming", [
    ("2026-01-05T01:00:00Z", 1, 4),
    ("2026-01-07T18:00:00Z", None, 4),
    ("2026-01-08T12:00:00Z", None, 4),
    ("2026-01-12T12:00:00Z", None, 4),
    ("2026-12-31T23:59:59Z", None, 5),
    ("2028-01-01T00:00:00Z", None, None),
])
async def test_current_and_next(client, monkeypatch, instant, current, upcoming):
    monkeypatch.setattr(calendar, "now_utc", lambda: datetime.fromisoformat(instant))
    for route, expected in [("current", current), ("next", upcoming)]:
        response = await client.get(f"calendar/{route}")
        if expected is None:
            assert response.status_code == 404
        else:
            assert response.status_code == 200
            assert response.json()["meeting_key"] == expected


async def test_sessions(client):
    entries = (await client.get("meetings/1/sessions")).json()
    assert [item["session_key"] for item in entries] == [10, 11]
    assert entries[0]["date_end"] == "2026-01-04T23:00:00-03:00"
    assert entries[1]["is_cancelled"] is True
    assert (await client.get("sessions/11")).json() == entries[1]
    assert (await client.get("meetings/4/sessions")).json() == []


@pytest.mark.parametrize("route", ["meetings/99", "meetings/99/sessions", "sessions/99"])
async def test_missing_resource(client, route):
    assert (await client.get(route)).status_code == 404


async def test_missing_database(client, monkeypatch, tmp_path):
    absent = tmp_path / "missing.db"
    monkeypatch.setattr(calendar, "DEFAULT_DB", absent)
    assert (await client.get("calendar/2026")).status_code == 503
    assert not absent.exists()
    assert (await client.get("health")).status_code == 200


async def test_invalid_parameters(client):
    assert (await client.get("calendar/invalid")).status_code == 422
    assert (await client.get("sessions/0")).status_code == 422


async def test_all_events_and_year_filter(client):
    entries = (await client.get("events")).json()
    assert [entry["meeting_key"] for entry in entries] == [1, 2, 3, 4, 5]
    assert entries[1]["meeting_name"] == "Pre-Season Testing"
    assert entries[2]["is_cancelled"] is True
    assert (await client.get("events?year=2026")).json() == entries[:4]
    assert (await client.get("events?year=2030")).json() == []
    assert (await client.get("events?year=invalid")).status_code == 422


async def test_upcoming_testing_and_next_gp(client, monkeypatch):
    monkeypatch.setattr(calendar, "now_utc", lambda: datetime.fromisoformat("2026-01-07T20:00Z"))
    testing = (await client.get("events/next")).json()
    assert testing == (await client.get("meetings/2")).json()
    assert testing["date_start"] == "2026-01-07T22:00:00-03:00"
    assert (await client.get("calendar/next")).json()["meeting_key"] == 4


@pytest.mark.parametrize("instant,expected", [
    ("2026-01-08T01:00Z", 4),
    ("2026-12-31T23:00Z", 5),
    ("2028-01-01T00:00Z", None),
])
async def test_next_event_boundaries(client, monkeypatch, instant, expected):
    monkeypatch.setattr(calendar, "now_utc", lambda: datetime.fromisoformat(instant))
    response = await client.get("events/next")
    if expected is None:
        assert response.status_code == 404
    else:
        assert response.json()["meeting_key"] == expected
